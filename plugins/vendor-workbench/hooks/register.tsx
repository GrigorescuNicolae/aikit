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
const initial: Workbench = { skills: [], selected: null, diff: '', output: '', error: '', busy: false, checked: false, repo: null, checkedAt: null, rawDiff: false }
const state = atom({ plugin: 'vendor-workbench', key: 'workbench' } as const, initial)
const MAX_DIFF = 14000

const repoOf = ($: EngineInterface) => $.plugin.root.replace(/[\\/]+plugins[\\/]vendor-workbench$/, '')
const script = (root: string, name: string) => `${root}/scripts/${name}`
const firstDrifted = (rows: SkillRow[]) => rows.find(row => row.commits > 0)?.name ?? null
const plural = (n: number, one: string) => `${n} ${n === 1 ? one : `${one}s`}`

async function inRepo($: EngineInterface, repo: string): Promise<boolean> {
  const root = await $.session.root()
  const result = await $.process.run(['git', 'rev-parse', '--show-toplevel'], { cwd: root })
  return result.exitCode === 0 && result.stdout.trim() === repo && (root === repo || root.startsWith(`${repo}/`))
}

async function readStatus($: EngineInterface, root: string): Promise<SkillRow[]> {
  const raw = await $.process.run(['python3', script(root, 'vendor-sync.py'), 'status', '--json'], { cwd: root })
  if (raw.exitCode !== 0 || raw.isStdoutTruncated) throw new Error(raw.stderr || 'Could not read complete vendor status')
  return (JSON.parse(raw.stdout) as { skills: SkillRow[] }).skills
}

/* Selecting a skill with upstream changes loads its diff at once: there is no separate Diff step. */
async function select($: EngineInterface, name: string | null) {
  await update($, state, old => ({ ...old, selected: name, diff: '', output: '', error: '', rawDiff: false }))
  const row = (await read($, state)).skills.find(item => item.name === name)
  if (row && row.commits > 0) await run($, 'diff', row.name)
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
      const rows = action === 'fetch' ? await readStatus($, root) : (JSON.parse(result.stdout) as { skills: SkillRow[] }).skills
      const first = firstDrifted(rows)
      await update($, state, old => ({ ...old, skills: rows, selected: first, checked: true, diff: '', output: '', busy: false, rawDiff: false, checkedAt: action === 'fetch' ? Date.now() : old.checkedAt }))
      if (first) await run($, 'diff', first)
      return
    }
    if (action === 'diff') {
      await update($, state, old => ({ ...old, diff: result.stdout.slice(0, MAX_DIFF) + (result.stdout.length > MAX_DIFF ? '\n[diff clipped; run vendor-sync.py diff for full patch]' : '') + truncated, busy: false }))
      return
    }
    await update($, state, old => ({ ...old, output: result.stdout + truncated, busy: false, diff: '' }))
    if (action === 'merge' || action === 'skip') {
      const rows = await readStatus($, root)
      const next = firstDrifted(rows)
      await update($, state, old => ({ ...old, skills: rows, selected: next, rawDiff: false }))
      if (next) await run($, 'diff', next)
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
    const label = action === 'merge' ? `Apply update to ${row.name}` : `Mark ${row.name} as reviewed`
    const answer = await $.ui.ask(action === 'merge'
      ? `Apply ${plural(row.commits, 'upstream commit')} to ${row.name}?`
      : `Mark ${row.name} as reviewed without changing any files?`, [label, 'Cancel'])
    if (answer !== label) return
  } catch { return }
  const root = repoOf($)
  if (!(await inRepo($, root))) return
  let latest: SkillRow[]
  try { latest = await readStatus($, root) } catch (error) {
    await update($, state, old => ({ ...old, error: String(error), diff: '' }))
    return
  }
  const now = latest.find(item => item.name === row.name)
  if (!now || now.sha !== row.sha || now.upstream_sha !== row.upstream_sha) {
    await update($, state, old => ({ ...old, error: 'Upstream changed while you were reviewing. Check for updates and look again.', diff: '' }))
    return
  }
  await run($, action, row.name)
}

function ago(at: number | null) {
  if (!at) return 'Not checked this session'
  const min = Math.floor((Date.now() - at) / 60000)
  return min < 1 ? 'Checked just now' : `Checked ${min} min ago`
}

/* ── Readable changes: prose diffs as word edits under their section headings ── */

type Seg = { t: string; k: 'same' | 'del' | 'add' }
type Change = { kind: 'edit'; segs: Seg[] } | { kind: 'del' | 'add'; lines: string[] }
type Group = { file: string; section: string; changes: Change[] }

const tokens = (text: string) => text.match(/\s+|[^\s]+/g) ?? []

function wordDiff(a: string, b: string): { segs: Seg[]; sim: number } {
  const x = tokens(a), y = tokens(b), n = x.length, m = y.length
  if (n * m > 400000) return { segs: [], sim: 0 }
  const L = Array.from({ length: n + 1 }, () => new Uint32Array(m + 1))
  for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--)
    L[i][j] = x[i] === y[j] ? L[i + 1][j + 1] + 1 : Math.max(L[i + 1][j], L[i][j + 1])
  const segs: Seg[] = []
  const push = (t: string, k: Seg['k']) => { const last = segs[segs.length - 1]; if (last && last.k === k) last.t += t; else segs.push({ t, k }) }
  let i = 0, j = 0, common = 0
  while (i < n || j < m) {
    if (i < n && j < m && x[i] === y[j]) { if (x[i].trim()) common++; push(x[i], 'same'); i++; j++ }
    else if (i < n && (j === m || L[i + 1][j] >= L[i][j + 1])) push(x[i++], 'del')
    else push(y[j++], 'add')
  }
  const words = (list: string[]) => list.filter(t => t.trim()).length
  return { segs, sim: (2 * common) / Math.max(1, words(x) + words(y)) }
}

/* Groups a unified diff by file and Markdown section. Paired lines that mostly agree become one
   word-level edit; a reflowed paragraph is compared as a whole; a rewrite stays old block, new block. */
function readable(diff: string): Group[] {
  const groups: Group[] = []
  let file = '', heading = '', line = 0, header = false
  let del: string[] = [], add: string[] = [], at = 0
  const flush = () => {
    const d = del.filter(l => l.trim()), a = add.filter(l => l.trim())
    del = []; add = []
    if (!d.length && !a.length) return
    const section = heading || `line ${at}`
    let group = groups[groups.length - 1]
    if (!group || group.file !== file || group.section !== section) groups.push(group = { file, section, changes: [] })
    const pairs: [string, string][] = d.length === a.length ? d.map((l, k) => [l, a[k]]) : d.length && a.length ? [[d.join(' '), a.join(' ')]] : []
    const edits = pairs.map(([o, n]) => wordDiff(o, n))
    if (pairs.length && edits.every(e => e.sim >= 0.4)) { edits.forEach(e => group.changes.push({ kind: 'edit', segs: e.segs })); return }
    if (d.length) group.changes.push({ kind: 'del', lines: d })
    if (a.length) group.changes.push({ kind: 'add', lines: a })
  }
  for (const raw of diff.split('\n')) {
    if (raw.startsWith('diff --git ')) {
      flush(); header = true; heading = ''
      const path = raw.split(' b/').pop() ?? raw
      file = path.match(/skills\/[^/]+\/(.+)$/)?.[1] ?? path
      continue
    }
    if (raw.startsWith('@@')) {
      flush(); header = false
      line = Number(raw.match(/\+(\d+)/)?.[1] ?? 0)
      const context = raw.replace(/^@@[^@]*@@\s*/, '')
      if (context.startsWith('#')) heading = context.replace(/^#+\s*/, '')
      continue
    }
    if (header || raw.startsWith('\\')) continue
    const body = raw.slice(1)
    if (raw.startsWith('-')) { if (!del.length && !add.length) at = line; del.push(body); continue }
    if (raw.startsWith('+')) { if (!del.length && !add.length) at = line; add.push(body); line++; continue }
    flush()
    if (/^#+\s/.test(body)) heading = body.replace(/^#+\s*/, '')
    if (body === '---' && line <= 1) heading = 'frontmatter'
    else if (body === '---' && heading === 'frontmatter') heading = ''
    line++
  }
  flush()
  return groups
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
    await $.ui.open({ id: PANE, title: 'Vendor skills', focus: true, closeOnEscape: true, rows: 24, columns: 78 })
    await run($, 'status')
    return { text: 'Vendor skills workbench opened.' }
  })

  on('ui.render', { component: 'Pane', requestId: PANE }, async ($, e) => {
    const { Box, Text, Button } = $.ui.resolve(e)
    const s = await read($, state)
    const sel = s.skills.find(row => row.name === s.selected)
    const width = Math.max(40, Math.min(e.props.bodyColumns || 76, 76))
    const rows = [...s.skills].sort((a, b) => b.commits - a.commits)
    const nameWidth = Math.max(10, ...s.skills.map(row => row.name.length)) + 2
    const anyDrift = s.skills.some(row => row.commits > 0)
    const reviewable = !s.busy && !!sel && sel.commits > 0 && !!s.diff
      && !s.diff.includes('[diff clipped;') && !s.diff.includes('[output truncated]')

    const rawDiff = <Box paddingX={1} backgroundColor={CODE_BG} flexDirection="column">
      {s.diff.split('\n').slice(0, 400).map((line, i) => <Text key={`d${i}`} color={line.startsWith('+') ? GREEN : line.startsWith('-') ? RED : line.startsWith('@@') ? CYAN : COMMENT}>{line || ' '}</Text>)}
    </Box>

    const changes = () => {
      const groups = readable(s.diff)
      const toggle = <Button key="raw" label={s.rawDiff ? 'Readable view' : 'Raw diff'} plain dimColor onPress={() => void update($, state, old => ({ ...old, rawDiff: !old.rawDiff }))} />
      if (s.rawDiff || !groups.length) return <Box flexDirection="column">{groups.length > 0 && toggle}{rawDiff}</Box>
      const count = groups.reduce((sum, g) => sum + g.changes.length, 0)
      const files = [...new Set(groups.map(g => g.file))]
      const row = (key: string, mark: string, color: string, content: unknown) =>
        <Box key={key} flexDirection="row"><Box width={2} flexShrink={0}><Text color={color} bold>{mark}</Text></Box><Box flexDirection="column" flexShrink={1}>{content}</Box></Box>
      return <Box flexDirection="column" gap={1}>
        <Box justifyContent="space-between">
          <Text color={COMMENT}>{plural(count, 'change')} in {files.join(', ')} · <Text color={RED} strikethrough>removed</Text> <Text color={GREEN} bold>added</Text></Text>
          {toggle}
        </Box>
        {groups.map((g, gi) => <Box key={`g${gi}`} flexDirection="column" gap={1}>
          {files.length > 1 && (gi === 0 || groups[gi - 1].file !== g.file) && <Text color={FOREGROUND} bold>{g.file}</Text>}
          <Text color={CYAN}>§ {g.section}</Text>
          {g.changes.map((c, ci) => c.kind === 'edit'
            ? row(`c${gi}-${ci}`, '~', YELLOW, <Text color={FOREGROUND}>{c.segs.map((sg, k) => sg.k === 'same' ? sg.t
                : <Text key={`s${k}`} color={sg.k === 'del' ? RED : GREEN} strikethrough={sg.k === 'del'} bold={sg.k === 'add'}>{sg.t}</Text>)}</Text>)
            : row(`c${gi}-${ci}`, c.kind === 'del' ? '−' : '+', c.kind === 'del' ? RED : GREEN,
                c.lines.map((l, k) => <Text key={`l${k}`} color={c.kind === 'del' ? RED : GREEN}>{l}</Text>)))}
        </Box>)}
      </Box>
    }

    const decide = () => {
      if (!reviewable || !sel) return <Text color={COMMENT}>{s.busy ? 'Loading changes…' : 'Changes could not be shown in full; review them in the terminal.'}</Text>
      return <Box flexDirection="column">
        <Box gap={2}>
          {sel.mode === 'merge' && <Button key="merge" label="Apply update" variant="primary" onPress={() => void choose($, 'merge')} />}
          <Button key="skip" label="Mark as reviewed" onPress={() => void choose($, 'skip')} />
        </Box>
        {sel.mode === 'watch' && <Text color={COMMENT}>Watch-only: copy anything you want by hand, then mark it reviewed.</Text>}
      </Box>
    }

    return <Box flexDirection="column" width={width} gap={1}>
      <Box justifyContent="space-between">
        <Text color={FOREGROUND} bold>Vendored skills</Text>
        <Box gap={2}>
          <Text color={COMMENT}>{s.busy ? 'Working…' : ago(s.checkedAt)}</Text>
          <Button key="check" label="Check for updates" variant={anyDrift ? undefined : 'primary'} onPress={() => void run($, 'fetch')} />
        </Box>
      </Box>

      <Box flexDirection="column">
        <Text color={COMMENT}>{'  ' + 'Skill'.padEnd(nameWidth)}{'Source'.padEnd(15)}Status</Text>
        {rows.map(row => {
          const isSel = row.name === sel?.name
          const changed = row.commits > 0
          return <Button key={`skill-${row.name}`} plain onPress={() => void select($, row.name)}>
            <Text color={BLUE}>{isSel ? "› " : "  "}</Text>
            <Text color={changed || isSel ? FOREGROUND : COMMENT} bold={isSel}>{row.name.padEnd(nameWidth)}</Text>
            <Text color={COMMENT}>{row.source.padEnd(15)}</Text>
            <Text color={changed ? YELLOW : COMMENT}>{changed ? plural(row.commits, 'update') : 'up to date'}</Text>
          </Button>
        })}
      </Box>

      {sel && <Box flexDirection="column" borderStyle="round" borderColor={sel.commits ? YELLOW : COMMENT} paddingX={1} width={width}>
        <Text color={FOREGROUND} bold>{sel.name}</Text>
        <Text color={COMMENT}>From {sel.source} · {sel.mode === 'merge' ? 'updates can be applied here' : 'watch-only, apply by hand'} · pinned {sel.sha.slice(0, 7)}</Text>
        {sel.commits === 0
          ? <Text color={GREEN}>✓ Matches upstream. Nothing to do.</Text>
          : <Box flexDirection="column" gap={1} marginTop={1}>{s.diff && changes()}{decide()}</Box>}
      </Box>}

      {s.error && <Text color={RED}>{s.error.slice(0, 3000)}</Text>}
      {s.output && <Text color={FOREGROUND}>{s.output.slice(0, 3000)}</Text>}

      <Box justifyContent="space-between">
        <Button key="lint" label="Lint skills" dimColor onPress={() => void run($, 'lint')} />
        <Button key="close-vendor" label="Close" role="dismiss" dimColor onPress={() => $.ui.close({ id: PANE })} />
      </Box>
    </Box>
  })
}
