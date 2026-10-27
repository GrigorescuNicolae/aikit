import { atom, memberOf, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { AutoStarting, McpState, SetupTool, Settings, ToolboxTab } from '../types'
import { autoStarting, errorText, importServer, inspectLaunch, mcpProfiles, normalizeMcpMode, openMcpSession, profileIdentity, restoreProfile, updatePlugins, MCP_MODES } from './mcp'

import { markdown } from './markdown'
import { drawFlowcharts, inspect, install, TOOLS } from './setup'
import { BLUE, CYAN, GREEN, RED, PURPLE, YELLOW, ORANGE, COMMENT, FOREGROUND, HIGHLIGHT, CODE_BG } from './palette'

const STORE_KEY = 'settings'
const OUTPUT_MAX_LINES = 10
const SLASH_COMMAND = /^(\/[\w:-]+)(?:\s+([\s\S]*))?$/

const settings = atom({ plugin: 'toolbox', key: 'settings' } as const, { claudeTail: true, diffs: true, outputs: false })
const isOpen = atom({ plugin: 'toolbox', key: 'isOpen' } as const, false)
const durationMs = atom({ plugin: 'toolbox', key: 'durationMs' } as const, 0)
const activeTurn = atom({ plugin: 'toolbox', key: 'activeTurn' } as const, null)
const answerMetrics = atom({ plugin: 'toolbox', key: 'answerMetrics' } as const, null)
const workingMessages = atom({ plugin: 'toolbox', key: 'workingMessages' } as const, false)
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
]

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

const isClaudeTail = async ($: EngineInterface) => (await read($, settings)).claudeTail

async function toggle($: EngineInterface, key: keyof Settings) {
  await $.store.set(STORE_KEY, await update($, settings, current => ({ ...current, [key]: !current[key] })))
}

async function openMcp($: EngineInterface) {
  let claimed = false
  const snapshot = await update($, mcp, current => {
    claimed = !current.loading && !current.applying
    return claimed ? { ...current, loading: true, permissionMode: 'auto', error: undefined } : current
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

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    const stored = (await $.store.get(STORE_KEY)) as Partial<Settings> | undefined
    await update($, settings, current => ({ ...current, ...stored }))
    await update($, mcp, state => ({ ...state, permissionMode: normalizeMcpMode(state.permissionMode), applying: false, opened: false, loading: false, notice: undefined }))
    await $.command.register({ name: 'toolbox', description: 'Open or close the toolbox' })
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
      if (await read($, activeTurn)) await update($, memberOf(workingMessages, { requestId: messageKey(result.uuid) }), () => true)
      await update($, activeTurn, turn => turn && ({ ...turn, messageId: result.uuid }))
    }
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
    const ran = await next(e)
    const ms = (await $.clock.now()) - startedAt
    if (ms >= 100) await update($, memberOf(durationMs, { requestId: e.tool_use_id }), () => ms)
    return ran
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (e.props.hasSurvey || !(await read($, isOpen))) return next(e)
    const { Box, Button, Text } = $.ui.resolve(e)
    const current = await read($, settings)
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
            <Text color={FOREGROUND} dimColor={key !== 'claudeTail' && !current.claudeTail}>{label}</Text>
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
              () => update($, mcp, state => state.loading || state.applying ? state : ({ ...state, selected: [...state.active], permissionMode: 'auto', opened: false, error: undefined, notice: undefined })))}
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

  on('ui.render', { component: 'ToolGroup' }, async ($, e, next) =>
    (await isClaudeTail($)) ? next({ ...e, props: { ...e.props, isExpanded: true } }) : next(e),
  )

  on('ui.render', { component: 'ToolUse' }, async ($, e, next) => {
    if (!(await isClaudeTail($))) return next(e)
    const { Text } = $.ui.resolve(e)
    const { tool, input, output, isRunning, isErrored, isInterrupted } = e.props
    const summary = summarize(input)
    const hunks = hunksOf(output)
    const ms = await read($, memberOf(durationMs, e))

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
  })

  on('ui.render', { component: 'ToolResult' }, async ($, e, next) => {
    const current = await read($, settings)
    if (!current.claudeTail) return next(e)
    const { Box, Code, Text } = $.ui.resolve(e)
    const hunks = hunksOf(e.props.output)

    if (hunks.length > 0) {
      return current.diffs
        ? <Box paddingLeft={2}><Code format="diff" source={unifiedDiff(hunks)} /></Box>
        : <Box />
    }

    const streams = current.outputs ? outputStreams(e.props.tool, e.props.output) : []
    if (streams.length === 0) return <Box />

    return (
      <Box flexDirection="column" paddingLeft={2}>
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
