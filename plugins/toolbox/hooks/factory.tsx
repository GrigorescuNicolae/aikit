import { atom, read, update } from 'claude-code'
import type { EngineInterface as Engine } from 'claude-code'

import type { FactorySnapshot, FactoryWaiting } from '../types'

/*
 * The Factory band: what the @swamp/stagecraft factories in this repo wait on a person for, and a link to the
 * stagecraft studio. Decisions are taken in the studio or through Claude, never from the band.
 */

const FACTORY_DIR = 'models/@swamp/stagecraft/factory'
const STUDIO_DIR = 'models/@swamp/stagecraft/studio'

// Bump the tag when a snapshot's fields change: a value an earlier version stored is then read as null.
const snapshot = atom({ plugin: 'toolbox', key: 'factorySnapshot' } as const, null, { shape: 'factory-3' })
const isRefreshing = atom({ plugin: 'toolbox', key: 'factoryRefreshing' } as const, false)
// The studio's address once its serve has said it; null while none runs.
const studioUrl = atom({ plugin: 'toolbox', key: 'factoryStudioUrl' } as const, null)

type Waiting = {
  items: {
    key: string
    title: string | null
    stage: string
    cycle: number
    waiting: { since: string; exits: { transition: string; manual: boolean; gateIds: string[] }[] } | null
    parked: ({ kind: 'dispatch-cap' } | { kind: 'cycle-limit'; transition: string; to: string })[]
  }[]
  problems: { key: string; error: string }[]
}

// The session's folder, the swamp repo's root above it (empty outside one), the refresh under way and the studio
// serve this module started, if any.
let sessionCwd = ''
let root = ''
let refreshing: Promise<void> | null = null
let swampBin: string | null = null
let studioStarting = false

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

/** The instances in one of the repo's model folders, by name. */
async function instances($: Engine, dir: string) {
  const listed = await $.process.run(['ls', dir], { cwd: root })
  return listed.exitCode === 0 ? String(listed.stdout).split('\n').filter(f => f.endsWith('.yaml')).map(f => f.slice(0, -5)) : []
}

/** A factory's `waiting` record: every work item held by a person or parked until an override. */
async function readWaiting($: Engine, factory: string): Promise<{ items: FactoryWaiting[]; problems: string[] }> {
  const out = await swamp($, ['behavior', 'run', factory, 'waiting'])
  const record = (out.dataArtifacts as { name: string; attributes: Waiting }[] | undefined)?.find(a => a.name === 'waiting')?.attributes
  const items: FactoryWaiting[] = []
  for (const item of record?.items ?? []) {
    const gates = [...new Set((item.waiting?.exits ?? []).flatMap(x => x.gateIds))]
    const manual = (item.waiting?.exits ?? []).filter(x => x.manual).map(x => x.transition)
    const parked = item.parked.map(p => p.kind === 'cycle-limit' ? `cycle limit on ${p.transition} → ${p.to}` : 'dispatch limit')
    items.push({ factory, key: item.key, title: item.title, stage: item.stage, cycle: item.cycle, since: item.waiting?.since ?? null, gates, manual, parked })
  }
  return { items, problems: (record?.problems ?? []).map(p => `${p.key}: ${p.error}`) }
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
        await update($, snapshot, () => ({ isSwampRepo: false, factories: [], hasStudio: false, waiting: [], problems: [], error: null }))
        return
      }
      const factories = await instances($, FACTORY_DIR)
      const hasStudio = (await instances($, STUDIO_DIR)).length > 0
      const waiting: FactoryWaiting[] = []
      const problems: string[] = []
      for (const name of factories) {
        const found = await readWaiting($, name)
        waiting.push(...found.items)
        problems.push(...found.problems)
      }
      await update($, snapshot, () => ({ isSwampRepo: true, factories, hasStudio, waiting, problems, error: null }))
    } catch (err) {
      await update($, snapshot, s => ({
        isSwampRepo: !!root, factories: s?.factories ?? [], hasStudio: s?.hasStudio ?? false,
        waiting: s?.waiting ?? [], problems: s?.problems ?? [], error: String((err as Error).message ?? err),
      }))
    } finally {
      refreshing = null
      await update($, isRefreshing, () => false)
    }
  })()
  return refreshing
}

/** A factory moves only through swamp commands, so their end is the moment to look again. */
export const movesFactory = (command: string | undefined) =>
  /\bswamp (repo init|init|behavior (create|run)|model (create|run|method run)|workflow run)\b/.test(command ?? '')

/** Asks the agent to set up what the band found missing. */
async function askClaude($: Engine, missing: 'repo' | 'factory' | 'studio') {
  const text = {
    repo: 'Factory: this folder is not a swamp repo yet. Set it up with `swamp repo init`, then set up a stagecraft factory for it with the stagecraft skill, planning the stages with me first.',
    factory: 'Factory: this swamp repo has no stagecraft factory yet. Set one up with the stagecraft skill, planning the stages with me first.',
    studio: 'Factory: this repo has no stagecraft studio yet. Create one with `swamp behavior create @swamp/stagecraft/studio studio`; the Factory band starts it.',
  }[missing]
  await $.prompt.submit({ text })
}

/** Starts the repo's studio for the session's life and keeps its address; the module's unload stops it. */
async function openStudio($: Engine) {
  if (studioStarting || await read($, studioUrl)) return
  const [studio] = await instances($, STUDIO_DIR)
  if (!studio) return askClaude($, 'studio')
  studioStarting = true
  const bin = await findSwamp($)
  void (async () => {
    try {
      for await (const { text } of $.process.spawn({ argv: [bin, 'behavior', 'run', studio, 'serve', '--no-telemetry'], cwd: root })) {
        const url = /studio: (http:\/\/\S+)/.exec(text)?.[1]
        if (url) await update($, studioUrl, () => url)
      }
    } catch (err) {
      $.ui.toast(`The studio did not start: ${(err as Error).message}`)
    } finally {
      studioStarting = false
      await update($, studioUrl, () => null)
    }
  })()
}

/** How long ago an ISO time was, shortly. */
function ago(iso: string | null, now: number) {
  if (!iso) return ''
  const minutes = Math.max(0, Math.round((now - Date.parse(iso)) / 60_000))
  return minutes < 60 ? `${minutes}m` : minutes < 48 * 60 ? `${Math.round(minutes / 60)}h` : `${Math.round(minutes / 1440)}d`
}

type Elements = ReturnType<Engine['ui']['resolve']>

/**
 * The band: one line per work item a person holds, else a quiet "nothing waits on you"; the studio's link or the
 * button that starts it; with no factory, what is missing and a button to have it built.
 */
export async function factoryBand($: Engine, { Box, Button, Link, Text }: Elements) {
  const snap = await read($, snapshot)
  const loading = await read($, isRefreshing)
  const url = await read($, studioUrl)
  const header = (title: string, status: string, color: string, studio = false) => (
    <Box>
      <Text dimColor>Factory · </Text>
      <Text weight="bold">{title}</Text>
      <Text color={color}> {status}   </Text>
      {snap?.error && <Text color="error">error: {snap.error}   </Text>}
      {studio && (url
        ? <Link key="factory-studio-link" href={url} label={`studio ${url}`} />
        : <Button key="factory-studio" label={snap?.hasStudio ? 'Studio' : 'Set up studio'} onPress={() => openStudio($)} />)}
      {studio && <Text> </Text>}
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
          <Button key="factory-build" label="Build a factory" onPress={() => askClaude($, snap.isSwampRepo ? 'factory' : 'repo')} />
        </Box>
      </Box>
    )
  }

  const title = snap.factories.join(', ')
  const count = snap.waiting.length
  const now = Date.now()
  return (
    <Box flexDirection="column">
      {count === 0
        ? header(title, 'nothing waits on you', 'success', true)
        : header(title, `✋ ${count} ${count === 1 ? 'work item waits' : 'work items wait'} on you`, 'warning', true)}
      {snap.waiting.map(w => (
        <Box key={`factory-wait-${w.factory}-${w.key}`}>
          <Text color="warning">{w.parked.length ? '⏸ ' : '✋ '}</Text>
          <Text weight="bold">{w.key}</Text>
          {w.title && <Text dimColor> {w.title}</Text>}
          <Text> · {w.stage}{w.cycle > 1 ? ` (round ${w.cycle})` : ''}</Text>
          {w.gates.length > 0 && <Text color="warning"> · approve {w.gates.join(', ')}</Text>}
          {w.manual.length > 0 && <Text dimColor> · or {w.manual.join(', ')}</Text>}
          {w.parked.map(p => <Text key={`factory-park-${w.key}-${p}`} color="warning"> · {p}</Text>)}
          {w.since && <Text dimColor> · {ago(w.since, now)}</Text>}
          {snap.factories.length > 1 && <Text dimColor> ({w.factory})</Text>}
        </Box>
      ))}
      {snap.problems.map(p => <Text key={`factory-problem-${p}`} color="error">{p}</Text>)}
    </Box>
  )
}
