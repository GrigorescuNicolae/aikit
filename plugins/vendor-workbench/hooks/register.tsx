import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'
import type { SkillRow, Workbench } from '../types'

/* Tokyo Night, matching the toolbox mod */
const FOREGROUND = '#c0caf5'
const COMMENT = '#565f89'
const GREEN = '#9ece6a'
const YELLOW = '#e0af68'
const RED = '#f7768e'
const BLUE = '#7aa2f7'
const CYAN = '#7dcfff'
const CODE_BG = '#1f2335'

const PANE = 'vendor-workbench'
const initial: Workbench = { skills: [], selected: null, diff: '', output: '', error: '', busy: false, checked: false, repo: null }
const state = atom({ plugin: 'vendor-workbench', key: 'workbench' } as const, initial)
const MAX_DIFF = 14000

const repoOf = ($: EngineInterface) => $.plugin.root.replace(/[\\/]+plugins[\\/]vendor-workbench$/, '')
const script = (root: string, name: string) => `${root}/scripts/${name}`

async function inRepo($: EngineInterface, repo: string): Promise<boolean> {
  const root = await $.session.root()
  const result = await $.process.run(['git', 'rev-parse', '--show-toplevel'], { cwd: root })
  return result.exitCode === 0 && result.stdout.trim() === repo && (root === repo || root.startsWith(`${repo}/`))
}

async function run($: EngineInterface, action: string, name?: string) {
  const root = repoOf($)
  if (!(await inRepo($, root))) {
    await update($, state, old => ({ ...old, error: 'Open /vendor from the aikit repository only.', busy: false }))
    return
  }
  await update($, state, old => ({ ...old, busy: true, error: '', output: '', diff: action === 'diff' || action === 'fetch' || action === 'status' ? '' : old.diff }))
  try {
    const cmd = action === 'lint'
      ? ['python3', script(root, 'lint-skills.py')]
      : ['python3', script(root, 'vendor-sync.py'), action, ...(action === 'status' ? ['--json'] : name ? [name] : [])]
    const result = await $.process.run(cmd, { cwd: root, timeoutMs: action === 'fetch' ? 180000 : 90000 })
    const truncated = result.isStdoutTruncated || result.isStderrTruncated ? '\n[output truncated]' : ''
    if (result.isStdoutTruncated && action === 'diff') throw new Error('Diff output was truncated; inspect it in the terminal before any merge or skip.')
    if (result.exitCode !== 0) {
      await update($, state, old => ({ ...old, error: (result.stderr || result.stdout || `Exit ${result.exitCode}`) + truncated, busy: false }))
      return
    }
    if (action === 'status' || action === 'fetch') {
      // Fetch refreshes upstream, then a separate cached status call gives structured rows.
      const raw = action === 'fetch'
        ? await $.process.run(['python3', script(root, 'vendor-sync.py'), 'status', '--json'], { cwd: root })
        : result
      if (raw.exitCode !== 0 || raw.isStdoutTruncated) throw new Error(raw.stderr || 'Could not read complete vendor status')
      const rows = (JSON.parse(raw.stdout) as { skills: SkillRow[] }).skills
      await update($, state, old => ({ ...old, skills: rows, selected: old.selected && rows.some(row => row.name === old.selected) ? old.selected : (rows[0]?.name ?? null), checked: true, diff: '', output: action === 'fetch' ? 'Upstream refreshed.' : '', busy: false }))
      return
    }
    if (action === 'diff') {
      await update($, state, old => ({ ...old, diff: result.stdout.slice(0, MAX_DIFF) + (result.stdout.length > MAX_DIFF ? '\n[diff clipped; run vendor-sync.py diff for full patch]' : '') + truncated, busy: false }))
      return
    }
    await update($, state, old => ({ ...old, output: result.stdout + truncated, busy: false, diff: '' }))
    if (action === 'merge' || action === 'skip') {
      const status = await $.process.run(['python3', script(root, 'vendor-sync.py'), 'status', '--json'], { cwd: root })
      if (status.exitCode !== 0 || status.isStdoutTruncated) throw new Error(status.stderr || 'Could not read vendor status')
      const rows = (JSON.parse(status.stdout) as { skills: SkillRow[] }).skills
      await update($, state, old => ({ ...old, skills: rows }))
    }
  } catch (error) {
    await update($, state, old => ({ ...old, error: String(error), busy: false }))
  }
}

async function choose($: EngineInterface, action: 'merge' | 'skip') {
  const current = await read($, state)
  const row = current.skills.find(item => item.name === current.selected)
  if (!row || current.busy || !current.checked || !current.diff || current.diff.includes('[diff clipped;') || current.diff.includes('[output truncated]') || row.commits === 0) return
  if (action === 'merge' && row.mode !== 'merge') return
  try {
    const label = action === 'merge' ? `Merge ${row.name}` : `Skip ${row.name}`
    const answer = await $.ui.ask(`${action === 'merge' ? 'Merge' : 'Mark as reviewed without applying'} ${row.name} (${row.commits} upstream commits)?`, [label, 'Cancel'])
    if (answer !== label) return
  } catch { return }
  const root = repoOf($)
  if (!(await inRepo($, root))) return
  const latest = await $.process.run(['python3', script(root, 'vendor-sync.py'), 'status', '--json'], { cwd: root })
  if (latest.exitCode !== 0 || latest.isStdoutTruncated) {
    await update($, state, old => ({ ...old, error: latest.stderr || 'Could not verify upstream state', diff: '' }))
    return
  }
  const now = (JSON.parse(latest.stdout) as { skills: SkillRow[] }).skills.find(item => item.name === row.name)
  if (!now || now.sha !== row.sha || now.upstream_sha !== row.upstream_sha) {
    await update($, state, old => ({ ...old, error: 'Upstream changed since Diff. Refresh and review it again.', diff: '' }))
    return
  }
  await run($, action, row.name)
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    await $.command.register({ name: 'vendor', description: 'Open aikit vendor skills workbench' })
    return started
  })

  on('command.run', { command: 'vendor' }, async $ => {
    const root = repoOf($)
    if (!(await inRepo($, root))) return { text: '/vendor works only inside the aikit repository.' }
    await update($, state, old => ({ ...old, repo: root }))
    await $.ui.open({ id: PANE, title: 'Vendor skills', focus: true, closeOnEscape: true, rows: 20, columns: 74 })
    await run($, 'status')
    return { text: 'Vendor skills workbench opened.' }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Button } = $.ui.resolve(e)
    const current = await read($, state)
    const selected = current.skills.find(row => row.name === current.selected)
    const width = Math.max(40, Math.min(e.props.bodyColumns || 72, 72))
    const nameWidth = Math.max(10, ...current.skills.map(row => row.name.length)) + 2
    const sources = [...new Set(current.skills.map(row => row.source))]
    const drift = current.skills.filter(row => row.commits > 0).length
    const reviewable = !current.busy && !!selected && selected.commits > 0 && !!current.diff
      && !current.diff.includes('[diff clipped;') && !current.diff.includes('[output truncated]')

    const state_of = (row: SkillRow) => row.commits > 0
      ? { mark: `+${row.commits}`, color: YELLOW }
      : { mark: '✓', color: GREEN }

    return <Box flexDirection="column" width={width}>
      <Box justifyContent="space-between">
        <Text color={FOREGROUND} bold>Vendored skills</Text>
        <Text color={drift ? YELLOW : COMMENT}>{current.busy ? 'working' : drift ? `${drift} drifted` : 'all current'}</Text>
      </Box>
      <Text color={COMMENT}>Pinned upstream commits. Check fetches; Diff reads the cache.</Text>

      <Box flexDirection="column" marginTop={1}>
        {sources.map(source => {
          const rows = current.skills.filter(row => row.source === source)
          return <Box key={`source-${source}`} flexDirection="column" marginBottom={1}>
            <Text color={COMMENT}>{source}</Text>
            {rows.map(row => {
              const isSelected = row.name === current.selected
              const st = state_of(row)
              return <Button key={`skill-${row.name}`} plain
                onPress={() => void update($, state, old => ({ ...old, selected: row.name, diff: '', output: '', error: '' }))}>
                <Text color={isSelected ? BLUE : COMMENT}>{isSelected ? ' › ' : '   '}</Text>
                <Text color={isSelected ? FOREGROUND : FOREGROUND} bold={isSelected}>{row.name.padEnd(nameWidth)}</Text>
                <Text color={COMMENT}>{row.mode.padEnd(7)}{row.sha.slice(0, 7)}  </Text>
                <Text color={st.color}>{st.mark}</Text>
              </Button>
            })}
          </Box>
        })}
      </Box>

      {selected && selected.commits > 0 && <Text color={YELLOW}>{selected.name}: {selected.files.join(', ')}</Text>}
      {current.error && <Text color={RED}>{current.error.slice(0, 3000)}</Text>}
      {current.output && <Text color={FOREGROUND}>{current.output.slice(0, 3000)}</Text>}
      {current.diff && <Box marginTop={1} paddingX={1} backgroundColor={CODE_BG} flexDirection="column">
        {current.diff.split('\n').slice(0, 400).map((line, i) => <Text key={`d${i}`} color={line.startsWith('+') ? GREEN : line.startsWith('-') ? RED : line.startsWith('@@') ? CYAN : COMMENT}>{line || ' '}</Text>)}
      </Box>}

      <Box marginTop={1} justifyContent="space-between">
        <Box gap={2}>
          <Button key="check" label="Check upstream" onPress={() => void run($, 'fetch')} />
          {selected && selected.commits > 0 && <Button key="diff" label="Diff" onPress={() => void run($, 'diff', selected.name)} />}
          {reviewable && selected?.mode === 'merge' && <Button key="merge" label="Merge" variant="primary" onPress={() => void choose($, 'merge')} />}
          {reviewable && <Button key="skip" label="Skip" onPress={() => void choose($, 'skip')} />}
          <Button key="lint" label="Lint" dimColor onPress={() => void run($, 'lint')} />
        </Box>
        <Button key="close-vendor" label="Close" role="dismiss" dimColor onPress={() => $.ui.close({ id: PANE })} />
      </Box>
    </Box>
  })
}
