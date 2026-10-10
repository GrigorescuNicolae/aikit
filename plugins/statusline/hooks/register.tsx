import { atom, read, update } from 'claude-code'
import type { EngineInterface, Register } from 'claude-code'

import type { Line } from '../types'

const line = atom({ plugin: 'statusline', key: 'line' } as const, null)

const BAR_WIDTH = 10

const formatTokens = (n: number) =>
  n >= 1e6 ? `${+(n / 1e6).toFixed(1)}M` : n >= 1e3 ? `${Math.round(n / 1e3)}k` : `${n}`

const barColor = (percent: number) => (percent >= 80 ? 'red' : percent >= 50 ? 'yellow' : 'green')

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

export const register: Register = on => {
  on('session.start', async ($, e, next) => {
    const started = await next(e)
    await refresh($)
    return started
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
      </Box>
    )
  })
}
