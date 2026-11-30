import { atom, memberOf, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { AutoStarting, McpState, SetupTool, Settings, ToolboxTab, ToolCallGroup } from '../types'
import { autoStarting, errorText, importServer, inspectLaunch, mcpProfiles, normalizeMcpMode, openMcpSession, profileIdentity, restoreProfile, updatePlugins, MCP_MODES } from './mcp'

import { factoryBand, movesFactory, refreshFactory, startFactory } from './factory'
import { markdown } from './markdown'
import { drawFlowcharts, inspect, install, TOOLS } from './setup'
import { BLUE, CYAN, GREEN, RED, PURPLE, YELLOW, ORANGE, COMMENT, FOREGROUND, HIGHLIGHT, CODE_BG } from './palette'

const STORE_KEY = 'settings'
const OUTPUT_MAX_LINES = 10
const SLASH_COMMAND = /^(\/[\w:-]+)(?:\s+([\s\S]*))?$/

const settings = atom({ plugin: 'toolbox', key: 'settings' } as const, { claudeTail: true, diffs: true, outputs: false, factory: false })
const isOpen = atom({ plugin: 'toolbox', key: 'isOpen' } as const, false)
const durationMs = atom({ plugin: 'toolbox', key: 'durationMs' } as const, 0)
const activeTurn = atom({ plugin: 'toolbox', key: 'activeTurn' } as const, null)
const answerMetrics = atom({ plugin: 'toolbox', key: 'answerMetrics' } as const, null)
const workingMessages = atom({ plugin: 'toolbox', key: 'workingMessages' } as const, false)
const toolGroup = atom({ plugin: 'toolbox', key: 'toolGroup' } as const, null)
const groupOf = atom({ plugin: 'toolbox', key: 'groupOf' } as const, null)
const groupOpen = atom({ plugin: 'toolbox', key: 'groupOpen' } as const, false)
const callRun = atom({ plugin: 'toolbox', key: 'callRun' } as const, null)
/* the group the model's next call joins; text or a new turn closes it */
const openGroup = atom({ plugin: 'toolbox', key: 'openGroup' } as const, null as string | null)
const mcp = atom({ plugin: 'toolbox', key: 'mcp' } as const, {
  loading: false, profiles: [], selected: [], active: [], permissionMode: 'auto', launch: null, applying: false, opened: false, autoStarting: [],
} as McpState)

const TOOLBOX_WIDTH = 56
/* profiles beyond this count go into two columns */
const ONE_COLUMN_MAX = 5
const tab = atom({ plugin: 'toolbox', key: 'tab' } as const, 'view' as ToolboxTab)
const setup = atom({ plugin: 'toolbox', key: 'setup' } as const, [] as SetupTool[])
/* the profiles to make always on stay folded until asked for */
const restoreOpen = atom({ plugin: 'toolbox', key: 'restoreOpen' } as const, false)

const TABS: { key: ToolboxTab; hotkey: string; label: string }[] = [
  { key: 'view', hotkey: 'v', label: 'View' },
  { key: 'mcp', hotkey: 'm', label: 'MCP' },
  { key: 'plugins', hotkey: 'u', label: 'Plugins' },
  { key: 'setup', hotkey: 's', label: 'Setup' },
]

const TOGGLES: { key: keyof Settings; hotkey: string; label: string }[] = [
  { key: 'claudeTail', hotkey: 'p', label: 'Pro View' },
  { key: 'diffs', hotkey: 'd', label: 'Edit diffs' },
  { key: 'outputs', hotkey: 'o', label: 'Tool outputs' },
  { key: 'factory', hotkey: 'f', label: 'Factory' },
]

/* the toggles that only change Pro View's drawing */
const PRO_VIEW_ONLY: (keyof Settings)[] = ['diffs', 'outputs']

const SUMMARY_KEYS = ['file_path', 'command', 'pattern', 'path', 'description', 'url', 'query', 'skill']

/* Nerd Font glyphs (Font Awesome range) */
const TOOL_ICONS: Record<string, string> = {
  Bash: '', BashOutput: '', PowerShell: '',
  Read: '',
  Edit: '', Write: '', NotebookEdit: '',
  Grep: '', Glob: '',
  WebFetch: '', WebSearch: '',
  Task: '', Agent: '',
  TaskCreate: '', TaskUpdate: '', TaskList: '', TaskGet: '', TodoWrite: '',
  AskUserQuestion: '',
  Skill: '',
  Workflow: '',
}

type Hunk = { oldStart: number; oldLines: number; newStart: number; newLines: number; lines: string[] }

const iconFor = (tool: string) => TOOL_ICONS[tool] ?? (tool.startsWith('mcp__') ? '' : '⚙')

/* Match stored message UUIDs to terminal text-block IDs. */
const messageKey = (id: string) => id.replace(/^([\da-f]{8}-[\da-f]{4}-[\da-f]{4}-[\da-f]{4})-[\da-f]{12}$/i, '$1-000000000000')

const firstLine = (text: string) => {
  const line = text.split('\n')[0] ?? ''
  return line.length > 80 ? `${line.slice(0, 80)}…` : line
}

const summarize = (input: unknown) => {
  if (typeof input !== 'object' || input === null) return ''
  const value = SUMMARY_KEYS.map(key => (input as Record<string, unknown>)[key]).find(v => typeof v === 'string')
  return typeof value === 'string' ? firstLine(value) : ''
}

const hunksOf = (output: unknown): Hunk[] => {
  const patch = (output as { structuredPatch?: unknown } | undefined)?.structuredPatch
  return Array.isArray(patch) ? patch : []
}

const unifiedDiff = (hunks: Hunk[]) =>
  hunks
    .flatMap(hunk => [`@@ -${hunk.oldStart},${hunk.oldLines} +${hunk.newStart},${hunk.newLines} @@`, ...hunk.lines])
    .join('\n')

const countLines = (hunks: Hunk[], marker: string) =>
  hunks.reduce((sum, hunk) => sum + hunk.lines.filter(line => line.startsWith(marker)).length, 0)

const formatDuration = (ms: number) => {
  const seconds = ms / 1000
  return seconds < 60 ? `${seconds.toFixed(1)}s` : `${Math.floor(seconds / 60)}m${Math.floor(seconds % 60)}s`
}

/* Long calls stand out: dim under 10s, yellow to 30s, orange past it */
const durationColor = (ms: number) => (ms < 10_000 ? COMMENT : ms < 30_000 ? YELLOW : ORANGE)

const STOP_LABELS: Record<string, { label: string; color: string }> = {
  aborted: { label: '⊘ interrupted', color: YELLOW },
  refusal: { label: '⚠ refused', color: RED },
  error: { label: '✗ error', color: RED },
}

/* Share of the prompt the cache served, out of everything the turn sent */
const cacheHitPercent = (usage: { input_tokens: number; cache_read_input_tokens: number; cache_creation_input_tokens: number }) => {
  const total = usage.input_tokens + usage.cache_read_input_tokens + usage.cache_creation_input_tokens
  return total > 0 ? Math.round((usage.cache_read_input_tokens / total) * 100) : undefined
}

const STATUS_GLYPHS: Record<string, { glyph: string; color: string }> = {
  completed: { glyph: '✓', color: GREEN },
  failed: { glyph: '✗', color: RED },
}

const statusGlyph = (status: string | undefined) =>
  status === undefined ? undefined : STATUS_GLYPHS[status] ?? { glyph: '⊘', color: YELLOW }

/* stdout/stderr of a shell call, or the text a tool returned; Read stays out, the file is a click away */
const outputStreams = (tool: string, output: unknown): { text: string; color: string }[] => {
  if (tool === 'Read') return []
  if (typeof output === 'string') return [{ text: output, color: FOREGROUND }]
  const { stdout, stderr } = (output ?? {}) as { stdout?: unknown; stderr?: unknown }
  return [
    { text: stdout, color: FOREGROUND },
    { text: stderr, color: RED },
  ].filter((stream): stream is { text: string; color: string } => typeof stream.text === 'string' && /\S/.test(stream.text))
}

/* The verdict of a command sits at its end: keep the tail */
const tail = (text: string) => {
  const lines = text.replace(/\r\n/g, '\n').replace(/\n+$/, '').split('\n')
  return { cut: Math.max(0, lines.length - OUTPUT_MAX_LINES), lines: lines.slice(-OUTPUT_MAX_LINES) }
}

/* calls that ask the person something stand alone and close the group before them */
const UNGROUPED = new Set(['AskUserQuestion', 'EnterPlanMode', 'ExitPlanMode'])

const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`
const times = (n: number) => (n === 1 ? 'once' : `${n} times`)

/* what a group's line says each kind of call did, in the order the kinds first ran */
type Category = { tools: string[]; phrase: (n: number) => string; byFile?: true }
const CATEGORIES: Category[] = [
  { tools: ['Read'], phrase: n => `read ${plural(n, 'file')}`, byFile: true },
  { tools: ['Grep', 'Glob'], phrase: n => `searched ${times(n)}` },
  { tools: ['Bash', 'BashOutput', 'PowerShell'], phrase: n => `ran ${plural(n, 'command')}` },
  { tools: ['Edit', 'Write', 'NotebookEdit'], phrase: n => `edited ${plural(n, 'file')}`, byFile: true },
  { tools: ['WebSearch'], phrase: n => `searched the web ${times(n)}` },
  { tools: ['WebFetch'], phrase: n => `fetched ${plural(n, 'page')}` },
  { tools: ['Agent', 'Task'], phrase: n => `ran ${plural(n, 'agent')}` },
]
const OTHER: Category = { tools: [], phrase: n => `used ${plural(n, 'tool')}` }

const groupPhrase = (group: ToolCallGroup) => {
  const counts = new Map<Category, Set<string>>()
  for (const call of group.calls) {
    const category = CATEGORIES.find(c => c.tools.includes(call.tool)) ?? OTHER
    const seen = counts.get(category) ?? new Set<string>()
    seen.add(category.byFile && call.file ? call.file : call.id)
    counts.set(category, seen)
  }
  const parts = [...counts].map(([category, seen]) => category.phrase(seen.size))
  const text = parts.length > 1 ? `${parts.slice(0, -1).join(', ')} and ${parts.at(-1)}` : parts[0] ?? ''
  return text.charAt(0).toUpperCase() + text.slice(1)
}

const isClaudeTail = async ($: EngineInterface) => (await read($, settings)).claudeTail

async function toggle($: EngineInterface, key: keyof Settings) {
  const next = await update($, settings, current => ({ ...current, [key]: !current[key] }))
  await $.store.set(STORE_KEY, next)
  if (key === 'factory' && next.factory) void refreshFactory($)
}

async function openMcp($: EngineInterface) {
  let claimed = false
  const snapshot = await update($, mcp, current => {
    claimed = !current.loading && !current.applying
    return claimed ? { ...current, loading: true, permissionMode: 'auto' as const, error: undefined } : current
  })
  if (!claimed) return
  try {
    const launch = snapshot.launch ?? await inspectLaunch($)
    const profiles = await mcpProfiles($, launch.profilesDir)
    const servers = await autoStarting($).catch(() => [])
    const active = launch.selected.map(name => profiles.find(profile => profileIdentity(profile.name) === profileIdentity(name))?.name ?? name)
    for (const name of active) if (!profiles.some(profile => profileIdentity(profile.name) === profileIdentity(name))) profiles.push({ name, error: 'Profile missing' })
    profiles.sort((a, b) => a.name.localeCompare(b.name))
    await update($, mcp, current => ({ ...current, launch, profiles, active, selected: [...active], autoStarting: servers, loading: false, error: undefined }))
  } catch (error) {
    await update($, mcp, current => ({ ...current, launch: null, loading: false, error: errorText(error) }))
  }
}


async function selectTab($: EngineInterface, key: ToolboxTab) {
  await update($, mcp, state => ({ ...state, error: undefined, notice: undefined, opened: false }))
  await update($, tab, () => key)
  if (key === 'mcp') await openMcp($)
  if (key === 'setup') await refreshSetup($)
}

/* the claim every long action takes, so two presses never run at once */
async function busyWith($: EngineInterface, work: () => Promise<string | undefined>) {
  let claimed = false
  await update($, mcp, state => {
    claimed = !state.applying && !state.loading
    return claimed ? { ...state, applying: true, opened: false, error: undefined, notice: undefined } : state
  })
  if (!claimed) return
  try {
    const notice = await work()
    await update($, mcp, state => ({ ...state, notice }))
  } catch (error) {
    await update($, mcp, state => ({ ...state, error: errorText(error) }))
  } finally {
    await update($, mcp, state => ({ ...state, applying: false }))
  }
}

async function importMcp($: EngineInterface, server: AutoStarting) {
  await busyWith($, async () => {
    const { launch } = await read($, mcp)
    if (!launch) throw new Error('Open the MCP list first.')
    await importServer($, launch.profilesDir, server)
    const [profiles, servers] = await Promise.all([mcpProfiles($, launch.profilesDir), autoStarting($)])
    await update($, mcp, state => ({ ...state, profiles, autoStarting: servers }))
    return `${server.name} is now a profile; it no longer starts by itself.`
  })
}

async function restoreMcp($: EngineInterface, name: string) {
  await busyWith($, async () => {
    const { launch } = await read($, mcp)
    if (!launch) throw new Error('Open the MCP list first.')
    await restoreProfile($, launch.profilesDir, name)
    const [profiles, servers] = await Promise.all([mcpProfiles($, launch.profilesDir), autoStarting($)])
    await update($, mcp, state => ({ ...state, profiles, autoStarting: servers, selected: state.selected.filter(selected => profileIdentity(selected) !== profileIdentity(name)) }))
    return `${name} starts by itself again; restart to load it.`
  })
}

async function refreshPlugins($: EngineInterface) {
  await busyWith($, async () => {
    const { updated, failed } = await updatePlugins($)
    if (failed.length) throw new Error(`Failed: ${failed.join(', ')}`)
    return updated.length ? `${updated.length} updated, restart to load.` : 'All up to date.'
  })
}

async function refreshSetup($: EngineInterface) {
  const tools = await inspect($).catch(() => [])
  await update($, setup, () => tools)
}

async function installTool($: EngineInterface) {
  await busyWith($, () => install($))
  await refreshSetup($)
}

async function applyMcp($: EngineInterface) {
  await busyWith($, async () => {
    const current = await read($, mcp)
    if (await read($, activeTurn)) throw new Error('Wait for the current turn to finish.')
    if (!current.launch) throw new Error('Cannot identify this Claude process.')
    await openMcpSession($, current.launch, current.selected, current.permissionMode)
    await update($, mcp, state => ({ ...state, opened: true }))
    return undefined
  })
}

/* Text from the model closes the open group; each tool call joins it, or opens one */
async function groupCalls($: EngineInterface, content: ReadonlyArray<{ type: string; [field: string]: unknown }>) {
  for (const block of content) {
    if (block.type === 'text' && typeof block.text === 'string' && /\S/.test(block.text)) {
      await update($, openGroup, () => null)
      continue
    }
    if (block.type !== 'tool_use' || typeof block.id !== 'string' || typeof block.name !== 'string') continue
    const id = block.id
    if (UNGROUPED.has(block.name)) {
      await update($, openGroup, () => null)
      continue
    }
    /* a call already grouped (a reload reads the transcript again) keeps its group */
    const known = await read($, memberOf(groupOf, { requestId: id }))
    if (known) {
      await update($, openGroup, () => known)
      continue
    }
    const file = (block.input as { file_path?: unknown } | undefined)?.file_path
    const call = { id, tool: block.name, summary: summarize(block.input), file: typeof file === 'string' ? file : undefined }
    const groupId = (await read($, openGroup)) ?? id
    await update($, openGroup, () => groupId)
    await update($, memberOf(toolGroup, { requestId: groupId }), group => ({ calls: [...(group?.calls ?? []), call] }))
    await update($, memberOf(groupOf, { requestId: id }), () => groupId)
  }
}

/* Calls made before this load (a resumed session, a reload) are grouped from the transcript */
async function groupHistory($: EngineInterface) {
  const messages = await $.session.messages({ as: 'api' })
  if (!Array.isArray(messages)) return
  await update($, openGroup, () => null)
  for (const message of messages as ReadonlyArray<{ role: string; content: unknown }>) {
    const content = Array.isArray(message.content) ? message.content as { type: string; [field: string]: unknown }[] : []
    if (message.role === 'assistant') {
      await groupCalls($, content)
      continue
    }
    /* a prompt closes the group; tool results (and the reminders riding on them) do not */
    if (!content.some(block => block.type === 'tool_result')) {
      await update($, openGroup, () => null)
      continue
    }
    for (const block of content) {
      if (block.type !== 'tool_result' || block.is_error !== true || typeof block.tool_use_id !== 'string') continue
      await update($, memberOf(callRun, { requestId: block.tool_use_id }), run => run ?? { endedAt: 0, isErrored: true })
    }
  }
}

type CallView = { id?: string; tool: string; input: unknown; output?: unknown; isRunning: boolean; isErrored: boolean; isInterrupted: boolean }
type Elements = ReturnType<EngineInterface['ui']['resolve']>

/* one call as one line: icon, tool, summary, duration, +/- counts, status */
async function callLine($: EngineInterface, { Text }: Elements, { id, tool, input, output, isRunning, isErrored, isInterrupted }: CallView) {
  const summary = summarize(input)
  const hunks = hunksOf(output)
  const ms = id ? await read($, memberOf(durationMs, { requestId: id })) : 0
  return (
    <Text>
      <Text color={BLUE}>{iconFor(tool)} {tool}</Text>
      {summary.length > 0 && <Text color={COMMENT}> {summary}</Text>}
      {!isRunning && ms >= 100 && <Text color={durationColor(ms)}> · {formatDuration(ms)}</Text>}
      {hunks.length > 0 && (
        <Text>
          {' '}<Text color={GREEN}>+{countLines(hunks, '+')}</Text> <Text color={RED}>-{countLines(hunks, '-')}</Text>
        </Text>
      )}
      {isRunning && <Text color={YELLOW}> ⏳ running</Text>}
      {isInterrupted && <Text color={YELLOW}> ⊘</Text>}
      {!isRunning && !isInterrupted && (isErrored
        ? <Text color={RED}> ✗ {typeof output === 'string' ? firstLine(output) : ''}</Text>
        : <Text color={GREEN}> ✓</Text>)}
    </Text>
  )
}

/* the group a call belongs to, when it has one and the row draws compact */
async function groupFor($: EngineInterface, id: string | undefined) {
  if (!id) return undefined
  const groupId = await read($, memberOf(groupOf, { requestId: id }))
  if (!groupId) return undefined
  const group = await read($, memberOf(toolGroup, { requestId: groupId }))
  if (!group) return undefined
  return { groupId, group, isOpen: await read($, memberOf(groupOpen, { requestId: groupId })) }
}

/* the group's own line: what it did, the call running now, how it ended, how long it took */
async function groupLine($: EngineInterface, { Box, Button, Text }: Elements, groupId: string, group: ToolCallGroup, isOpen: boolean) {
  const runs = await Promise.all(group.calls.map(call => read($, memberOf(callRun, { requestId: call.id }))))
  const running = group.calls.find((_, index) => runs[index] && runs[index]!.endedAt === undefined)
  const failed = runs.some(run => run?.isErrored)
  /* a failure read from the transcript has no times */
  const timed = runs.filter(run => run?.startedAt !== undefined)
  const started = timed.map(run => run!.startedAt!)
  const ended = timed.flatMap(run => (run!.endedAt !== undefined ? [run!.endedAt] : []))
  const ms = !running && started.length > 0 && ended.length > 0 ? Math.max(...ended) - Math.min(...started) : 0
  return (
    <Box>
      <Button key={`group-${groupId}`} plain onPress={() => update($, memberOf(groupOpen, { requestId: groupId }), open => !open)}>
        <Text color={COMMENT}>{isOpen ? '▾' : '▸'} </Text>
        <Text color={FOREGROUND}>{groupPhrase(group)}</Text>
      </Button>
      <Text>
        {running
          ? <Text color={YELLOW}> ⏳ {iconFor(running.tool)} {running.tool}{running.summary ? ` ${running.summary}` : ''}</Text>
          : failed ? <Text color={RED}> ✗</Text> : <Text color={GREEN}> ✓</Text>}
        {ms >= 100 && <Text color={durationColor(ms)}> · {formatDuration(ms)}</Text>}
      </Text>
    </Box>
  )
}

/* A call in a group: the first draws the group's line, the rest show while it is open or when they failed */
async function drawCall($: EngineInterface, elements: Elements, call: CallView, isExpanded: boolean) {
  const { Box } = elements
  const line = await callLine($, elements, call)
  const found = isExpanded ? undefined : await groupFor($, call.id)
  if (!found) return line
  const { groupId, group, isOpen } = found
  const isLeader = group.calls[0]?.id === call.id
  const shown = isOpen || call.isErrored
  if (!isLeader && !shown) return <Box />
  return (
    <Box flexDirection="column">
      {isLeader && await groupLine($, elements, groupId, group, isOpen)}
      {shown && <Box paddingLeft={2}>{line}</Box>}
    </Box>
  )
}

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    const stored = (await $.store.get(STORE_KEY)) as Partial<Settings> | undefined
    await update($, settings, current => ({ ...current, ...stored }))
    await update($, mcp, state => ({ ...state, permissionMode: normalizeMcpMode(state.permissionMode), applying: false, opened: false, loading: false, notice: undefined }))
    await $.command.register({ name: 'toolbox', description: 'Open or close the toolbox' })
    await groupHistory($).catch(() => undefined)
    await startFactory($, e.cwd)
    if ((await read($, settings)).factory) void refreshFactory($)
    return started
  })

  on('command.run', { command: 'toolbox' }, async $ => {
    const wasOpen = await read($, isOpen)
    await update($, isOpen, () => !wasOpen)
    return { text: wasOpen ? 'Toolbox closed.' : 'Toolbox opened.' }
  })

  on('turn.start', async ($, e, next) => {
    if (e.agentId) return next(e)
    await update($, activeTurn, () => ({ id: e.turnId }))
    await update($, openGroup, () => null)
    try {
      return await next(e)
    } catch (error) {
      await update($, activeTurn, turn => turn?.id === e.turnId ? null : turn)
      throw error
    }
  })

  on('session.append', { door: 'response' }, async ($, e, next) => {
    const result = await next(e)
    if (!e.agentId && e.message.type === 'assistant' && e.message.content.some(block => block.type === 'text' && typeof block.text === 'string' && block.text.length > 0)) {
      if (result.uuid && await read($, activeTurn)) await update($, memberOf(workingMessages, { requestId: messageKey(result.uuid) }), () => true)
      await update($, activeTurn, turn => turn && ({ ...turn, messageId: result.uuid }))
    }
    if (!e.agentId && e.message.type === 'assistant') await groupCalls($, e.message.content)
    return result
  })

  on('turn.complete', async ($, e, next) => {
    if (!e.agentId) {
      const turn = await read($, activeTurn)
      if (turn?.id === e.turnId && turn.messageId) {
        await update($, memberOf(answerMetrics, { requestId: messageKey(turn.messageId) }), () => ({
          durationMs: e.durationMs,
          outputTokens: e.usage?.output_tokens,
          cacheHitPercent: e.usage && cacheHitPercent(e.usage),
          reason: e.reason,
          refusalCategory: e.reason === 'refusal' ? e.refusal.category ?? undefined : undefined,
        }))
      }
      if (turn?.id === e.turnId) await update($, activeTurn, () => null)
    }
    return next(e)
  })

  on('tool.call', async ($, e, next) => {
    const startedAt = await $.clock.now()
    const run = memberOf(callRun, { requestId: e.tool_use_id })
    if (!e.agentId) await update($, run, () => ({ startedAt }))
    let ran
    try {
      ran = await next(e)
    } catch (error) {
      const endedAt = await $.clock.now()
      if (!e.agentId) await update($, run, current => current && ({ ...current, endedAt, isErrored: true }))
      throw error
    }
    const endedAt = await $.clock.now()
    const ms = endedAt - startedAt
    if (!e.agentId) await update($, run, current => current && ({ ...current, endedAt, isErrored: ran.deny !== undefined || ran.isError === true }))
    if (ms >= 100) await update($, memberOf(durationMs, { requestId: e.tool_use_id }), () => ms)
    if (e.tool === 'Bash' && movesFactory(e.command) && (await read($, settings)).factory) void refreshFactory($)
    return ran
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (e.props.hasSurvey) return next(e)
    const elements = $.ui.resolve(e)
    const { Box, Button, Text } = elements
    const current = await read($, settings)
    const factory = current.factory ? await factoryBand($, elements) : undefined
    if (!(await read($, isOpen))) {
      if (!factory) return next(e)
      const below = await next(e)
      return <Box flexDirection="column">{factory}{below}</Box>
    }
    const servers = await read($, mcp)
    const active = await read($, tab)
    const restoring = await read($, restoreOpen)
    const busy = await read($, activeTurn)
    const width = Math.min(TOOLBOX_WIDTH, e.props.bodyColumns || TOOLBOX_WIDTH)
    const locked = servers.applying || servers.loading
    const control = (key: string, label: string, disabled: boolean, onPress: () => unknown, hotkey?: string) => disabled
      ? <Box key={key}><Text dimColor>{hotkey ? `${hotkey}: ` : ''}{label}</Text></Box>
      : <Button key={key} plain label={label} hotkey={hotkey} onPress={onPress} />
    const heading = (label: string) => <Text color={COMMENT} bold>{label}</Text>
    const status = (
      <Box flexDirection="column">
        {servers.error && <Text color={RED} wrap="truncate-end">✗ {servers.error}</Text>}
        {servers.notice && <Text color={GREEN} wrap="truncate-end">✓ {servers.notice}</Text>}
      </Box>
    )

    const view = (
      <Box flexDirection="column">
        {TOGGLES.map(({ key, hotkey, label }) => (
          <Box justifyContent="space-between">
            <Text color={FOREGROUND} dimColor={PRO_VIEW_ONLY.includes(key) && !current.claudeTail}>{label}</Text>
            <Button key={key} hotkey={hotkey} plain label={current[key] ? '● On' : '○ Off'} onPress={() => toggle($, key)} />
          </Box>
        ))}
      </Box>
    )

    const isSelected = (name: string) => servers.selected.some(selected => profileIdentity(selected) === profileIdentity(name))
    const columns = servers.profiles.length > ONE_COLUMN_MAX ? 2 : 1
    /* the cells a name may take: the column less the engine's "1: " and the box */
    const nameCells = Math.floor((width - 4) / columns) - 7
    const fit = (name: string) => name.length > nameCells ? `${name.slice(0, Math.max(1, nameCells - 1))}…` : name
    const profileButton = (index: number) => {
      const profile = servers.profiles[index]!
      return control(`mcp-profile-${profile.name}`, `${isSelected(profile.name) ? '☑' : '☐'} ${fit(profile.name)}${profile.error ? ' ⚠' : ''}`,
        locked || (!!profile.error && !isSelected(profile.name)),
        () => update($, mcp, state => state.loading || state.applying ? state : ({ ...state, selected: isSelected(profile.name) ? state.selected.filter(name => profileIdentity(name) !== profileIdentity(profile.name)) : [...state.selected, profile.name] })),
        index < 9 ? String(index + 1) : undefined)
    }
    const rows = Math.ceil(servers.profiles.length / columns)
    const restartMode = MCP_MODES.find(mode => mode.value === normalizeMcpMode(servers.permissionMode))!
    const mcpTab = servers.loading ? <Text color={COMMENT}>Loading profiles…</Text> : (
      <Box flexDirection="column">
        {heading(`Profiles ${servers.selected.length}/${servers.profiles.length}`)}
        {servers.profiles.length === 0 && <Text color={COMMENT} wrap="wrap">None yet. Add {servers.launch?.profilesDir ?? '~/.claude/mcp-profiles'}/&lt;name&gt;.json</Text>}
        {Array.from({ length: rows }, (_, row) => (
          <Box key={`mcp-row-${row}`}>
            {Array.from({ length: columns }, (_, column) => row + column * rows).filter(index => index < servers.profiles.length).map(index => (
              <Box key={`mcp-cell-${index}`} width={Math.floor((width - 4) / columns)}>{profileButton(index)}</Box>
            ))}
          </Box>
        ))}
        {servers.autoStarting.length > 0 && (
          <Box flexDirection="column" marginTop={1}>
            {heading('Always on · press to make a profile')}
            {servers.autoStarting.map((server, index) => control(`mcp-import-${index}`,
              `↧ ${server.name}${server.project ? ` (${server.project.split(/[\\/]/).pop()})` : ''}`, locked, () => importMcp($, server)))}
          </Box>
        )}
        {servers.profiles.some(profile => !profile.error) && (
          <Box flexDirection="column" marginTop={1}>
            <Button key="mcp-restore-toggle" plain hotkey="e" label={`${restoring ? '▾' : '▸'} Make a profile always on`} onPress={() => update($, restoreOpen, open => !open)} />
            {restoring && servers.profiles.filter(profile => !profile.error).map((profile, index) => control(`mcp-restore-${index}`, `↥ ${profile.name}`, locked, () => restoreMcp($, profile.name)))}
          </Box>
        )}
        <Box marginTop={1} justifyContent="space-between">
          {control('mcp-mode', restartMode.label, locked,
            () => update($, mcp, state => state.loading || state.applying ? state : ({ ...state, permissionMode: MCP_MODES[(MCP_MODES.findIndex(mode => mode.value === state.permissionMode) + 1) % MCP_MODES.length]!.value })), 'r')}
          <Box gap={2}>
            {control('mcp-apply', servers.launch?.restart ? (servers.applying ? 'Restarting…' : 'Restart') : (servers.applying ? 'Opening…' : 'Open new'),
              !servers.launch || !!busy || locked, () => applyMcp($), 'a')}
            {control('mcp-cancel', 'Reset', locked,
              () => update($, mcp, state => state.loading || state.applying ? state : ({ ...state, selected: [...state.active], permissionMode: 'auto' as const, opened: false, error: undefined, notice: undefined })))}
          </Box>
        </Box>
        {servers.permissionMode === 'bypassPermissions' && <Text color={YELLOW}>⚠ All permission checks will be skipped.</Text>}
        {busy && <Text color={COMMENT}>Wait for the current turn to finish.</Text>}
        {servers.opened && <Text color={GREEN} wrap="truncate-end">✓ New Claude opened; this one stays open.</Text>}
      </Box>
    )

    const pluginsTab = (
      <Box flexDirection="column">
        <Text color={COMMENT} wrap="wrap">Refresh the marketplaces, then update every installed plugin.</Text>
        <Box marginTop={1}>
          {control('plugins-update', servers.applying ? 'Updating…' : 'Update all', locked, () => refreshPlugins($), 'a')}
        </Box>
      </Box>
    )

    const tools = await read($, setup)
    const setupTab = (
      <Box flexDirection="column">
        <Text color={COMMENT} wrap="wrap">Optional tools the toolbox uses when they are installed.</Text>
        {TOOLS.map(tool => {
          const found = tools.find(entry => entry.key === tool.key)
          return (
            <Box key={`setup-${tool.key}`} flexDirection="column" marginTop={1}>
              <Box justifyContent="space-between">
                <Text color={FOREGROUND} bold>{tool.label}</Text>
                {found === undefined ? <Text color={COMMENT}>checking…</Text>
                  : found.installed ? <Text color={GREEN}>✓ installed</Text>
                  : control(`setup-install-${tool.key}`, servers.applying ? 'Installing…' : 'Install', locked, () => installTool($), 'i')}
              </Box>
              <Text color={COMMENT} wrap="wrap">{tool.purpose}</Text>
              {found?.path && <Text color={COMMENT} wrap="truncate-middle">{found.path}</Text>}
            </Box>
          )
        })}
      </Box>
    )

    const below = await next(e)
    return (
      <Box flexDirection="column">
        {factory}
        <Box justifyContent="flex-end">
          <Box flexDirection="column" width={width} borderStyle="round" borderColor={COMMENT} paddingX={1}>
            <Box justifyContent="space-between">
              <Text color={ORANGE}>◆ TOOLBOX</Text>
              <Box gap={2}>
                {TABS.map(({ key, hotkey, label }) => key === active
                  ? <Text key={`tab-${key}`} color={ORANGE} bold underline>{label}</Text>
                  : control(`tab-${key}`, label, locked, () => selectTab($, key), hotkey))}
              </Box>
            </Box>
            <Text color={COMMENT}>{'─'.repeat(width - 4)}</Text>
            {active === 'view' ? view : active === 'mcp' ? mcpTab : active === 'setup' ? setupTab : pluginsTab}
            {status}
          </Box>
        </Box>
        {below}
      </Box>
    )
  })

  on('ui.render', { component: 'SessionMode' }, async ($, e) => {
    const { Box, Button, Text } = $.ui.resolve(e)
    const modes = e.props.modes.join(' & ')
    const arrow = (await read($, isOpen)) ? '▾' : '▴'

    return (
      <Box gap={2}>
        {modes.length > 0 && <Text dimColor>{modes}</Text>}
        <Button key="open-toolbox" plain label={`◆ Toolbox ${arrow}`} onPress={() => update($, isOpen, open => !open)} />
      </Box>
    )
  })

  on('ui.render', { component: 'UserMessage' }, async ($, e, next) => {
    if (!(await isClaudeTail($))) return next(e)
    const { Box, Text } = $.ui.resolve(e)
    const { text, origin, task } = e.props

    if (origin.kind === 'task-notification') {
      const status = statusGlyph(task?.status)
      return (
        <Box marginTop={1}>
          <Text>
            <Text color={PURPLE} bold>▌ Task</Text>
            <Text color={COMMENT}> {firstLine(text)}</Text>
            {status !== undefined && <Text color={status.color}> {status.glyph}</Text>}
            {task?.durationMs !== undefined && <Text color={durationColor(task.durationMs)}> · {formatDuration(task.durationMs)}</Text>}
          </Text>
        </Box>
      )
    }

    if (origin.kind !== 'composer') return next(e)

    const command = SLASH_COMMAND.exec(text)
    if (command) {
      const [, name, args = ''] = command
      return (
        <Box marginTop={1}>
          <Text>
            <Text color={PURPLE} bold>❯ {name}</Text>
            {args.length > 0 && <Text color={COMMENT}> {args}</Text>}
          </Text>
        </Box>
      )
    }

    return (
      <Box flexDirection="column" marginTop={1}>
        <Text color={CYAN} bold>▌ You</Text>
        <Box backgroundColor={HIGHLIGHT} paddingX={2}>
          <Text color={FOREGROUND}>{text}</Text>
        </Box>
      </Box>
    )
  })

  on('ui.render', { component: 'AssistantMessage' }, async ($, e, next) => {
    if (!(await isClaudeTail($))) return next(e)
    const t = $.ui.resolve(e)
    const { Box, Text } = t
    const message = { requestId: messageKey(e.requestId) }
    const metrics = await read($, memberOf(answerMetrics, message))
    const working = !metrics && (e.props.isSummary || await read($, memberOf(workingMessages, message)))
    const stop = metrics && STOP_LABELS[metrics.reason]
    const columns = Math.max(10, (e.viewport?.columns ?? 80) - 4)
    const drawn = await drawFlowcharts($, e.props.text).catch(() => undefined)

    return (
      <Box flexDirection="column" marginTop={e.props.isFirstOfReply ? 1 : 0}>
        {e.props.isFirstOfReply && (
          <Text>
            <Text color={working ? PURPLE : GREEN} bold>{working ? '▌ Claude › working' : '▌ Claude'}</Text>
            {metrics && <Text color={durationColor(metrics.durationMs)}> · {formatDuration(metrics.durationMs)}</Text>}
            {metrics?.outputTokens !== undefined && <Text color={COMMENT}> · {metrics.outputTokens.toLocaleString('en-US')} output tokens</Text>}
            {metrics?.cacheHitPercent !== undefined && <Text color={COMMENT}> · {metrics.cacheHitPercent}% cache</Text>}
            {stop && <Text color={stop.color}> · {stop.label}{metrics?.refusalCategory ? ` (${metrics.refusalCategory})` : ''}</Text>}
          </Text>
        )}
        <Box paddingLeft={2}>
          {markdown(t, e.props.text, columns, drawn)}
        </Box>
        {e.props.isSummary && <Box paddingLeft={2}><Text color={COMMENT}>· summary</Text></Box>}
      </Box>
    )
  })

  /* The engine's own fold (reads, searches) is drawn call by call, so its calls join our groups; ctrl+o unfolds it */
  on('ui.render', { component: 'ToolGroup' }, async ($, e, next) => {
    if (!(await isClaudeTail($))) return next(e)
    if (e.props.isExpanded) return next(e)
    const elements = $.ui.resolve(e)
    const { Box } = elements
    const rows = await Promise.all(e.props.calls.map(call => drawCall($, elements, { ...call, id: call.tool_use_id }, false)))
    return <Box flexDirection="column">{rows}</Box>
  })

  on('ui.render', { component: 'ToolUse' }, async ($, e, next) => {
    if (!(await isClaudeTail($))) return next(e)
    return drawCall($, $.ui.resolve(e), { ...e.props, id: e.props.tool_use_id ?? e.requestId }, e.props.isExpanded === true)
  })

  on('ui.render', { component: 'ToolResult' }, async ($, e, next) => {
    const current = await read($, settings)
    if (!current.claudeTail) return next(e)
    const { Box, Code, Text } = $.ui.resolve(e)
    const found = e.props.isExpanded ? undefined : await groupFor($, e.props.tool_use_id ?? e.requestId)
    if (found && !found.isOpen && !e.props.isErrored) return <Box />
    const indent = found ? 4 : 2
    const hunks = hunksOf(e.props.output)

    if (hunks.length > 0) {
      return current.diffs
        ? <Box paddingLeft={indent}><Code format="diff" source={unifiedDiff(hunks)} /></Box>
        : <Box />
    }

    const streams = current.outputs ? outputStreams(e.props.tool, e.props.output) : []
    if (streams.length === 0) return <Box />

    return (
      <Box flexDirection="column" paddingLeft={indent}>
        {streams.map(stream => {
          const { cut, lines } = tail(stream.text)
          return (
            <Box flexDirection="column">
              {cut > 0 && <Text color={COMMENT}>… +{cut} lines above</Text>}
              <Box flexDirection="column" backgroundColor={CODE_BG}>
                {lines.map(line => <Text color={stream.color}>{line}</Text>)}
              </Box>
            </Box>
          )
        })}
      </Box>
    )
  })
}
