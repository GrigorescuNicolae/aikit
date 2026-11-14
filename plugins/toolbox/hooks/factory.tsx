import { atom, read, update } from 'claude-code'
import type { EngineInterface as Engine } from 'claude-code'

import type { FactoryDefinition, FactoryGate, FactoryRun, FactorySnapshot } from '../types'

/* The Factory band: the current run of a @swamp/software-factory in this repo, its stages, and the owner's decisions. */

const FACTORY_DIR = 'models/@swamp/software-factory'
const HISTORY_ROWS = 12

// Bump the tag when a snapshot's fields change: a value an earlier version stored is then read as null.
const snapshot = atom({ plugin: 'toolbox', key: 'factorySnapshot' } as const, null, { shape: 'factory-2' })
const note = atom({ plugin: 'toolbox', key: 'factoryNote' } as const, '')
const isBusy = atom({ plugin: 'toolbox', key: 'factoryBusy' } as const, false)
const isRefreshing = atom({ plugin: 'toolbox', key: 'factoryRefreshing' } as const, false)

type Def = {
  stages: { id: string; terminal?: boolean; transitions?: { name: string; gates?: { type: string; config?: { id?: string } }[] }[] }[]
}
type StatusTransition = {
  name: string
  to: string
  cycleLimitBlocked?: boolean
  gates?: { type: string; pass: boolean }[]
}

const quoted = (s: string) => JSON.stringify(s)

/** What the run is doing, in the owner's words. */
const state = (r: FactoryRun) =>
  r.isTerminal ? (r.stageId === 'done' ? '✓ done' : 'aborted')
    : r.waiting.length > 0 ? '✋ waiting for you'
      : 'agent working'

// The session's folder, the swamp repo's root above it (empty outside one) and the refresh under way, if any.
let sessionCwd = ''
let root = ''
let refreshing: Promise<void> | null = null
let swampBin: string | null = null

/** The swamp executable: on PATH, else its default install place (~/.local/bin), which the hooks' PATH may lack. */
async function findSwamp($: Engine) {
  if (swampBin) return swampBin
  try {
    await $.process.run(['swamp', '--version'], { cwd: root })
    swampBin = 'swamp'
  } catch {
    const home = await $.process.run(['sh', '-c', 'printf %s "$HOME"'], { cwd: root })
    swampBin = `${String(home.stdout)}/.local/bin/swamp`
  }
  return swampBin
}

async function swamp($: Engine, args: string[]) {
  const bin = await findSwamp($)
  const { exitCode, stdout, stderr } = await $.process.run([bin, ...args, '--json', '--no-telemetry'], { cwd: root, timeoutMs: 60_000 })
  if (exitCode !== 0) throw new Error(stderr.trim().split('\n').pop() || `swamp ${args[0]} failed`)
  return JSON.parse(stdout)
}

async function query($: Engine, predicate: string, select: string) {
  return ((await swamp($, ['data', 'query', predicate, '--select', select])).results ?? []) as unknown[]
}

async function readFactory($: Engine, name: string): Promise<{ factory: FactoryDefinition; def: Def }> {
  const model = await swamp($, ['model', 'get', name])
  const def = model.globalArguments as Def
  return { def, factory: { name, stages: def.stages.map(s => ({ id: s.id, isTerminal: !!s.terminal })) } }
}

async function readRun($: Engine, name: string, def: Def, st: { workItem: string; stageId: string; cycles?: Record<string, number> }): Promise<FactoryRun> {
  const stage = def.stages.find(s => s.id === st.stageId)
  const isTerminal = !!stage?.terminal
  const waiting: FactoryGate[] = []
  let cycle = st.cycles?.[st.stageId] ?? 1
  let maxCycles = 5
  if (!isTerminal) {
    // status refreshes the run's status record; the factory evaluates every gate there.
    await swamp($, ['model', 'method', 'run', name, 'status', '--input', `workItem=${st.workItem}`])
    const [s] = (await query($, `modelName == ${quoted(name)} && name == ${quoted(`status-${st.workItem}`)}`,
      '{"stage": attributes.stage, "transitions": attributes.transitions}')) as { stage: { cycle: number; maxCycles: number }; transitions: StatusTransition[] }[]
    cycle = s?.stage.cycle ?? cycle
    maxCycles = s?.stage.maxCycles ?? maxCycles
    for (const t of s?.transitions ?? []) {
      // The limit belongs to the stage the move enters, and so does its override.
      if (t.cycleLimitBlocked) waiting.push({ id: `cycle-override:${t.to}`, transition: t.name })
      const failing = (t.gates ?? []).filter(g => !g.pass)
      // The owner decides only where a human gate is all that holds the move; global moves (abort) are left out.
      if (failing.length === 0 || failing.some(g => g.type !== 'human-approval')) continue
      const own = stage?.transitions?.find(d => d.name === t.name)
      for (const g of own?.gates ?? []) {
        if (g.type === 'human-approval' && g.config?.id && !waiting.some(w => w.id === g.config!.id)) waiting.push({ id: g.config.id, transition: t.name })
      }
    }
  }
  const rows = (await query($, `modelName == ${quoted(name)} && name == ${quoted(`journal-${st.workItem}`)} && version > 0`,
    '{"at": attributes.at, "summary": attributes.summary}')) as FactoryRun['history']
  return { factory: name, workItem: st.workItem, stageId: st.stageId, isTerminal, cycle, maxCycles, cycles: st.cycles ?? {}, waiting, history: rows.slice(-HISTORY_ROWS) }
}

/** Finds the swamp repo at or above the session's folder (it may start in a sub-folder such as web/). */
export async function startFactory($: Engine, cwd: string) {
  sessionCwd = cwd
  const found = await $.process.run(['sh', '-c', 'd="$1"; while [ "$d" != / ]; do [ -f "$d/.swamp.yaml" ] && { printf %s "$d"; exit 0; }; d=$(dirname "$d"); done; exit 1', 'sh', cwd])
    .catch(() => ({ exitCode: 1, stdout: '' }))
  root = found.exitCode === 0 ? String(found.stdout) : ''
}

export function refreshFactory($: Engine): Promise<void> {
  // One refresh at a time; a call during one waits for it.
  refreshing ??= (async () => {
    await update($, isRefreshing, () => true)
    try {
      // swamp may have been set up since the session started: look for it again.
      if (!root && sessionCwd) await startFactory($, sessionCwd)
      if (!root) {
        await update($, snapshot, () => ({ isSwampRepo: false, factories: [], runs: [], error: null }))
        return
      }
      const listed = await $.process.run(['ls', FACTORY_DIR], { cwd: root })
      const names = listed.exitCode === 0 ? String(listed.stdout).split('\n').filter((f: string) => f.endsWith('.yaml')).map((f: string) => f.slice(0, -5)) : []
      const factories: FactoryDefinition[] = []
      const runs: FactoryRun[] = []
      for (const name of names) {
        const { factory, def } = await readFactory($, name)
        factories.push(factory)
        const states = (await query($, `modelName == ${quoted(name)} && name.startsWith("state-")`, 'attributes')) as { workItem: string; stageId: string; cycles?: Record<string, number> }[]
        for (const st of states) runs.push(await readRun($, name, def, st))
      }
      await update($, snapshot, () => ({ isSwampRepo: true, factories, runs, error: null }))
    } catch (err) {
      await update($, snapshot, s => ({ isSwampRepo: !!root, factories: s?.factories ?? [], runs: s?.runs ?? [], error: String((err as Error).message ?? err) }))
    } finally {
      refreshing = null
      await update($, isRefreshing, () => false)
    }
  })()
  return refreshing
}

/** The factory moves only through swamp commands, so their end is the moment to look again. */
export const movesFactory = (command: string | undefined) => /\bswamp (repo init|model create|model method run|workflow run)\b/.test(command ?? '')

/** Asks the agent to set up what the band found missing. */
async function buildFactory($: Engine, isSwampRepo: boolean) {
  await $.prompt.submit({
    text: isSwampRepo
      ? 'Factory: this swamp repo has no software factory yet. Author a @swamp/software-factory for it with the software-factory skill, planning the stages with me first.'
      : 'Factory: this folder is not a swamp repo yet. Set it up with `swamp repo init`, then author a @swamp/software-factory for it with the software-factory skill, planning the stages with me first.',
  })
}

async function decide($: Engine, run: FactoryRun, gate: FactoryGate, verdict: 'approve' | 'reject') {
  if (await read($, isBusy)) return
  const why = (await read($, note)).trim()
  if (verdict === 'reject' && !why) {
    $.ui.toast('Write the reason for the rejection first.')
    return
  }
  await update($, isBusy, () => true)
  try {
    const who = await $.process.run(['git', 'config', 'user.name'], { cwd: root })
    const actor = who.stdout.trim() || 'owner'
    const args = ['model', 'method', 'run', run.factory, verdict, '--input', `workItem=${run.workItem}`, '--input', `gateId=${gate.id}`, '--input', `actor=${actor}`]
    await swamp($, why ? [...args, '--input', `note=${why}`] : args)
    await update($, note, () => '')
    $.ui.toast(verdict === 'approve' ? `${run.workItem}: approved (${gate.id}).` : `${run.workItem}: rejected (${gate.id}).`)
    // Wake the agent driving the factory: it starts a turn once the session is idle and moves the run on.
    await $.prompt.submit({
      text: `Factory: ${actor} ${verdict === 'approve' ? 'approved' : 'rejected'} ${gate.id} for ${run.workItem} (${run.factory})` +
        `${why ? `, with the reason: "${why}"` : ''}. The decision is recorded in the factory; continue the run from status.`,
    })
  } catch (err) {
    $.ui.toast(`The decision could not be recorded: ${(err as Error).message}`)
  } finally {
    await update($, isBusy, () => false)
    await refreshFactory($)
  }
}

type Elements = ReturnType<Engine['ui']['resolve']>

/**
 * The band: the newest run still in the factory, else the newest one that finished; with no run yet, the
 * factory's stages as they would run; with no factory, what is missing and a button to have it built.
 */
export async function factoryBand($: Engine, { Box, Button, Input, Text }: Elements) {
  const snap = await read($, snapshot)
  const loading = await read($, isRefreshing)
  const header = (title: string, status: string, color: string) => (
    <Box>
      <Text dimColor>Factory · </Text>
      <Text weight="bold">{title}</Text>
      <Text color={color}> {status}   </Text>
      {snap?.error && <Text color="error">error: {snap.error}   </Text>}
      <Button key="factory-refresh" label="⟳" onPress={() => refreshFactory($)} />
      {loading && <Text dimColor> Refreshing…</Text>}
    </Box>
  )
  if (!snap) return header('', '', 'inactive')

  if (snap.factories.length === 0) {
    return (
      <Box flexDirection="column">
        {header('No factory here', '', 'inactive')}
        <Box>
          <Text dimColor>{snap.isSwampRepo
            ? `This swamp repo has no factory in ${FACTORY_DIR}/.  `
            : 'This folder is not a swamp repo: no .swamp.yaml here or above.  '}</Text>
          <Button key="factory-build" label="Build a factory" onPress={() => buildFactory($, snap.isSwampRepo)} />
        </Box>
      </Box>
    )
  }

  const newest = (rs: FactoryRun[]) => [...rs].sort((a, b) => (b.history.at(-1)?.at ?? '').localeCompare(a.history.at(-1)?.at ?? ''))[0]
  const run = newest(snap.runs.filter(r => !r.isTerminal)) ?? newest(snap.runs)
  const factory = run ? snap.factories.find(f => f.name === run.factory) : snap.factories[0]
  const busy = await read($, isBusy)
  const draft = await read($, note)
  // The terminal stages are where a run ends: done is the last box, aborted only when it ended there.
  const nodes = (factory?.stages ?? []).filter(s => s.id !== 'aborted' || run?.stageId === 'aborted')
  const reviewNow = run?.stageId === 'code-review' && !run.isTerminal

  return (
    <Box flexDirection="column">
      {run
        ? header(run.workItem, state(run), run.waiting.length ? 'warning' : run.isTerminal ? 'success' : 'suggestion')
        : header(factory?.name ?? '', 'no run yet: ask Claude to start work on a work item', 'inactive')}

      <Box flexWrap="wrap" alignItems="center">
        {nodes.map((s, i) => {
          if (!run) {
            return (
              <Box key={`factory-stage-${s.id}`} alignItems="center">
                {i > 0 && <Text color="inactive">─▶</Text>}
                <Box flexDirection="column" borderStyle="dashed" borderColor="inactive" paddingX={1} minWidth={s.id.length + 4}>
                  <Text>{s.id}</Text>
                  <Text> </Text>
                </Box>
              </Box>
            )
          }
          const entries = run.cycles[s.id] ?? 0
          const isNow = s.id === run.stageId
          const isPast = !isNow && entries > 0
          const color = isNow ? (run.waiting.length ? 'warning' : run.isTerminal ? 'success' : 'suggestion') : isPast ? 'success' : 'inactive'
          const sub = isNow
            ? (run.isTerminal ? '✓ done' : run.waiting.length ? '✋ your call' : reviewNow ? `● round ${run.cycle}/${run.maxCycles}` : '● now')
            : isPast ? `✓ ${entries > 1 ? `${entries}×` : ''}` : ''
          return (
            <Box key={`factory-stage-${s.id}`} alignItems="center">
              {i > 0 && <Text color={isPast || isNow ? 'success' : 'inactive'}>─▶</Text>}
              <Box flexDirection="column" borderStyle={isPast || isNow ? 'round' : 'dashed'} borderColor={color} paddingX={1} minWidth={s.id.length + 4}>
                <Text weight={isNow ? 'bold' : 'regular'} color={isPast || isNow ? undefined : 'inactive'}>{s.id}</Text>
                <Text color={color}>{sub || ' '}</Text>
              </Box>
            </Box>
          )
        })}
      </Box>

      {run && run.waiting.length > 0 && (
        <Box flexDirection="column">
          {run.waiting.map(g => (
            <Box key={`factory-gate-${g.id}`}>
              <Text color="warning">{g.id.startsWith('cycle-override:') ? 'One more round?' : `Your call: ${g.id}`}  </Text>
              <Button key={`factory-approve:${g.id}`} variant="primary" label={busy ? '…' : 'Approve'} onPress={() => decide($, run, g, 'approve')} />
              <Text> </Text>
              <Button key={`factory-reject:${g.id}`} label="Reject" onPress={() => decide($, run, g, 'reject')} />
            </Box>
          ))}
          <Input key="factory-note" label="Reason (required to reject): " value={draft}
            onInput={v => update($, note, () => v)} onSubmit={v => update($, note, () => v)} />
        </Box>
      )}
    </Box>
  )
}
