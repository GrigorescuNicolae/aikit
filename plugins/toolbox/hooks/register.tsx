import { atom, memberOf, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Settings } from '../types'

import { markdown } from './markdown'
import { BLUE, CYAN, GREEN, RED, PURPLE, YELLOW, ORANGE, COMMENT, FOREGROUND, HIGHLIGHT, CODE_BG } from './palette'

const STORE_KEY = 'settings'
const OUTPUT_MAX_LINES = 10
const SLASH_COMMAND = /^(\/[\w:-]+)(?:\s+([\s\S]*))?$/

const settings = atom({ plugin: 'toolbox', key: 'settings' } as const, { claudeTail: true, diffs: true, outputs: false })
const isOpen = atom({ plugin: 'toolbox', key: 'isOpen' } as const, false)
const durationMs = atom({ plugin: 'toolbox', key: 'durationMs' } as const, 0)
const activeTurn = atom({ plugin: 'toolbox', key: 'activeTurn' } as const, null)
const answerMetrics = atom({ plugin: 'toolbox', key: 'answerMetrics' } as const, null)

const TOOLBOX_WIDTH = 44

const TOGGLES: { key: keyof Settings; hotkey: string; label: string }[] = [
  { key: 'claudeTail', hotkey: 'p', label: 'Pro View' },
  { key: 'diffs', hotkey: 'd', label: 'Edit diffs' },
  { key: 'outputs', hotkey: 'o', label: 'Tool outputs' },
]

const SUMMARY_KEYS = ['file_path', 'command', 'pattern', 'path', 'description', 'url', 'query']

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

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    const stored = (await $.store.get(STORE_KEY)) as Partial<Settings> | undefined
    await update($, settings, current => ({ ...current, ...stored }))
    await $.command.register({ name: 'toolbox', description: 'Open or close the toolbox' })
    return started
  })

  on('command.run', { command: 'toolbox' }, async $ => {
    const wasOpen = await read($, isOpen)
    await update($, isOpen, () => !wasOpen)
    return { text: wasOpen ? 'Toolbox closed.' : 'Toolbox opened.' }
  })

  on('turn.start', async ($, e, next) => {
    await update($, activeTurn, () => ({ id: e.turnId }))
    return next(e)
  })

  on('session.append', { door: 'response' }, async ($, e, next) => {
    const result = await next(e)
    if (!e.agentId && e.message.type === 'assistant' && e.message.content.some(block => block.type === 'text' && typeof block.text === 'string' && block.text.length > 0)) {
      await update($, activeTurn, turn => turn && ({ ...turn, messageId: result.uuid }))
    }
    return result
  })

  on('turn.complete', async ($, e, next) => {
    if (!e.agentId) {
      const turn = await read($, activeTurn)
      if (turn?.id === e.turnId && turn.messageId) {
        await update($, memberOf(answerMetrics, { requestId: turn.messageId }), () => ({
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
    const below = await next(e)

    return (
      <Box flexDirection="column">
        <Box justifyContent="flex-end">
          <Box flexDirection="column" width={TOOLBOX_WIDTH} borderStyle="round" borderColor={COMMENT} paddingX={1}>
            <Text color={ORANGE}>◆ T O O L B O X</Text>
            <Box flexDirection="column" marginTop={1}>
              {TOGGLES.map(({ key, hotkey, label }) => (
                <Box justifyContent="space-between">
                  <Text color={FOREGROUND} dimColor={key !== 'claudeTail' && !current.claudeTail}>{label}</Text>
                  <Button key={key} hotkey={hotkey} plain label={current[key] ? '● On' : '○ Off'} onPress={() => toggle($, key)} />
                </Box>
              ))}
            </Box>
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
    const metrics = await read($, memberOf(answerMetrics, e))
    const stop = metrics && STOP_LABELS[metrics.reason]

    return (
      <Box flexDirection="column" marginTop={e.props.isFirstOfReply ? 1 : 0}>
        {e.props.isFirstOfReply && (
          <Text>
            <Text color={GREEN} bold>▌ Claude</Text>
            {metrics && <Text color={durationColor(metrics.durationMs)}> · {formatDuration(metrics.durationMs)}</Text>}
            {metrics?.outputTokens !== undefined && <Text color={COMMENT}> · {metrics.outputTokens.toLocaleString('en-US')} output tokens</Text>}
            {metrics?.cacheHitPercent !== undefined && <Text color={COMMENT}> · {metrics.cacheHitPercent}% cache</Text>}
            {stop && <Text color={stop.color}> · {stop.label}{metrics?.refusalCategory ? ` (${metrics.refusalCategory})` : ''}</Text>}
          </Text>
        )}
        <Box paddingLeft={2}>
          {markdown(t, e.props.text, Math.max(10, (e.viewport?.columns ?? 80) - 4))}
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
