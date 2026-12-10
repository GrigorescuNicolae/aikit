import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register, Timer, TurnUsage } from 'claude-code'

import type { Cache, Line, Ttl } from '../types'

const line = atom({ plugin: 'statusline', key: 'line' } as const, null)
// survives a reload of this code; the shape tag declines what 0.1.3 kept there ({ at, now })
const cache = atom({ plugin: 'statusline', key: 'cache' } as const, null, { shape: 'request-v1' })

const BAR_WIDTH = 10
const TTL_MS: Record<Ttl, number> = { '5m': 5 * 60_000, '1h': 60 * 60_000 }
// from this prompt size an expired cache is worth a /compact before the next message
const BIG_PROMPT = 100_000

const formatTokens = (n: number) =>
  n >= 1e6 ? `${+(n / 1e6).toFixed(1)}M` : n >= 1e3 ? `${Math.round(n / 1e3)}k` : `${n}`

const barColor = (percent: number) => (percent >= 80 ? 'red' : percent >= 50 ? 'yellow' : 'green')

// Over 5 minutes left: whole minutes. Under: m:ss.
const clock = (ms: number) => {
  if (ms > 5 * 60_000) return `${Math.ceil(ms / 60_000)}m`
  const s = Math.ceil(ms / 1000)
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`
}

const hitColor = (percent: number) => (percent >= 80 ? 'green' : percent >= 40 ? 'yellow' : 'red')

// The lifetime the request gave what it wrote, the shorter when it wrote both;
// a request that only read keeps the lifetime of the entry it read.
const ttlOf = (u: TurnUsage, prev: Ttl | undefined): Ttl =>
  (u.ephemeral_5m_input_tokens ?? 0) > 0 ? '5m' : (u.ephemeral_1h_input_tokens ?? 0) > 0 ? '1h' : (prev ?? '5m')

// Why a request re-saved the prompt instead of reading it; undefined for a hit,
// or for a prompt that shrank (a /compact has nothing to read).
function missReason(prev: Cache, next: Pick<Cache, 'at' | 'model' | 'size' | 'read'>) {
  if (next.size < prev.size * 0.7 || next.read >= prev.size * 0.5) return undefined
  if (next.model !== prev.model) return 'model changed'
  if (next.at >= prev.at + TTL_MS[prev.ttl]) return 'the cache had expired'
  return 'prompt prefix changed (effort, tools, CLAUDE.md)'
}

function record(prev: Cache | null, u: TurnUsage, at: number): Cache {
  const read = u.cache_read_input_tokens
  const next = { at, model: u.model, size: read + u.cache_creation_input_tokens + u.input_tokens, read }
  return { ...next, ttl: ttlOf(u, prev?.ttl), missed: prev ? missReason(prev, next) : undefined, now: at }
}

function cacheView(c: Cache) {
  const ttlMs = TTL_MS[c.ttl]
  const left = Math.max(0, c.at + ttlMs - c.now)
  const share = left / ttlMs
  const color = left <= Math.max(60_000, ttlMs * 0.1) ? 'red' : share <= 0.4 ? 'yellow' : 'green'
  const hit = c.size === 0 ? 0 : Math.round((c.read / c.size) * 100)
  const advice =
    left === 0
      ? `next message re-saves ${formatTokens(c.size)} tokens${c.size >= BIG_PROMPT ? ' · /compact first' : ''}`
      : c.missed
        ? `re-saved: ${c.missed}`
        : color === 'red'
          ? `send a message to keep ${formatTokens(c.size)} warm`
          : 'warm, keep going'
  return {
    color,
    filled: Math.ceil(share * BAR_WIDTH),
    time: left === 0 ? 'expired' : `${clock(left)} / ${c.ttl}`,
    hit,
    advice,
  }
}

// What the row shows, so the clock redraws only when it changes.
const viewKey = (c: Cache) => {
  const v = cacheView(c)
  return `${v.color}|${v.filled}|${v.time}|${v.advice}`
}

async function refresh($: EngineInterface) {
  const [model, root, { context, cost }] = await Promise.all([$.session.model(), $.session.root(), $.session.usage()])
  const git = await $.process.run(['git', 'rev-parse', '--abbrev-ref', 'HEAD'])
  const next: Line = {
    model,
    percent: context.percent,
    tokens: context.tokens,
    window: context.window,
    cost: cost?.usd,
    branch: git.exitCode === 0 ? git.stdout.trim() : undefined,
    folder: root.split(/[\\/]/).filter(Boolean).pop() ?? root,
  }
  await update($, line, () => next)
}

let timer: Timer | undefined
let shown = ''

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    await refresh($)
    timer?.cancel()
    timer = $.clock.every(1000, async () => {
      const c = await read($, cache)
      if (c === null) return
      const ticked = { ...c, now: await $.clock.now() }
      const key = viewKey(ticked)
      if (key === shown) return
      shown = key
      await update($, cache, () => ticked)
    })
    return started
  })

  // /clear starts a new conversation with nothing cached; no session.start follows it
  on('session.end', async ($, e, next) => {
    if (e.reason === 'clear') await update($, cache, () => null)
    return next(e)
  })

  // each main-thread request: when it started, and what the cache did with it
  on('turn.step', async function* ($, e, next) {
    if (e.agentId !== undefined) return yield* next(e)
    const at = await $.clock.now()
    const r = yield* next(e)
    const u = r.usage
    if (u && u.cache_read_input_tokens + u.cache_creation_input_tokens > 0) {
      await update($, cache, (prev: Cache | null) => record(prev, u, at))
    }
    return r
  })

  on('turn.complete', async ($, e, next) => {
    const done = await next(e)
    await refresh($)
    return done
  })

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    const current = await read($, line)
    if (current === null || e.props.hasSurvey) return next(e)

    const { Box, Text } = $.ui.resolve(e)
    const percent = Math.min(100, Math.max(0, current.percent ?? 0))
    const filled = Math.round((percent / 100) * BAR_WIDTH)
    const warm = await read($, cache)
    const view = warm === null ? undefined : cacheView(warm)
    const above = await next(e)

    return (
      <Box flexDirection="column">
        {above}
        <Box justifyContent="space-between" marginTop={1}>
          <Box gap={2}>
            <Text color="blueBright">{current.folder}</Text>
            {current.branch !== undefined && <Text color="yellow">⎇ {current.branch}</Text>}
          </Box>
          <Box gap={2}>
            <Text color="cyan" bold>{current.model}</Text>
            {current.cost !== undefined && <Text color="#ff8c42">${current.cost.toFixed(2)}</Text>}
            {current.percent === undefined ? (
              <Text dimColor>ctx –</Text>
            ) : (
              <Text>
                <Text color={barColor(percent)}>{'━'.repeat(filled)}</Text>
                <Text dimColor>{'─'.repeat(BAR_WIDTH - filled)}</Text>
                <Text color={barColor(percent)}> {percent}%</Text>
                {percent >= 80 && current.tokens !== undefined && (
                  <Text color="magenta"> {formatTokens(current.tokens)}/{formatTokens(current.window)}</Text>
                )}
              </Text>
            )}
          </Box>
        </Box>
        {view !== undefined && (
          <Box gap={1}>
            <Text color="cyan">cache</Text>
            <Text>
              <Text color={view.color}>{'▰'.repeat(view.filled)}</Text>
              <Text dimColor>{'▱'.repeat(BAR_WIDTH - view.filled)}</Text>
            </Text>
            <Text color={view.color}>{view.time}</Text>
            <Text dimColor>·</Text>
            <Text color={hitColor(view.hit)}>{`${view.hit}% from cache`}</Text>
            <Text dimColor>·</Text>
            <Text color={view.color === 'green' ? undefined : view.color} dimColor={view.color === 'green'} wrap="truncate-end">
              {view.advice}
            </Text>
          </Box>
        )}
      </Box>
    )
  })
}
