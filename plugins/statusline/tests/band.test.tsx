import { expect, mock, test } from 'claude-code/testing'

const SURFACES = ['terminal', 'desktop'] as const

test('draws model, context bar, tokens, branch and folder above the prompt', async ($, on) => {
  on('session.start', () => ({ cwd: 'D:\\Research' }))
  on('ui.render', () => ({ type: 'Box', props: { key: 'engine' }, children: [{ type: 'Text', props: {}, children: ['engine'] }] }) as never)
  on('session.model', () => ({ value: 'Opus 5.5' }))
  on('session.root', () => ({ value: 'D:\\Research' }))
  on('session.usage', () => ({ value: { startedAt: 0, context: { tokens: 600_000, window: 1_000_000, percent: 60 }, rateLimits: {}, cost: { usd: 1.837 } } }) as never)
  on('process.run', () => ({ value: { exitCode: 0, stdout: 'main\n', stderr: '' } }) as never)

  await $.session.start({ cwd: 'D:\\Research', surface: 'terminal' } as never)

  for (const surface of SURFACES) {
    const ui = await $.ui.mount({ plugin: 'statusline', surface, component: 'AbovePrompt', props: {} as never })
    const texts = (await ui.findAll({ type: 'Text' })).map(t => t.text)
    expect(texts).toContain('Opus 5.5')
    expect(texts).toContain('$1.84')
    expect(texts).toContain('━━━━━━')
    expect(texts).toContain(' 60%')
    expect(texts.join('')).not.toContain('600k')
    expect(texts).toContain('⎇ main')
    expect(texts).toContain('Research')
    expect(await ui.find({ key: 'engine' })).toBeDefined()
  }
})

test('leaves the prompt to the engine before the first refresh', async ($, on) => {
  on('ui.render', () => ({ type: 'Box', props: { key: 'engine' }, children: [{ type: 'Text', props: {}, children: ['engine'] }] }) as never)
  const ui = await $.ui.mount({ plugin: 'statusline', surface: 'terminal', component: 'AbovePrompt', props: {} as never })
  expect(await ui.find({ key: 'engine' })).toBeDefined()
})

type Usage = { read?: number; write?: number; fresh?: number; ttl?: '5m' | '1h'; model?: string }

// A session whose main-thread requests report the usage the test gives, on a clock the test moves.
async function cacheSession($: any, on: any) {
  const clock = mock.clock(on, { now: 1_000_000 })
  let usage: Usage = {}
  on('ui.render', () => ({ type: 'Box', props: { key: 'engine' }, children: [] }) as never)
  on('session.model', () => ({ value: 'Opus 5.5' }))
  on('session.root', () => ({ value: '/repo' }))
  on('session.usage', () => ({ value: { startedAt: 0, context: { tokens: 0, window: 1_000_000, percent: 0 }, rateLimits: {} } }) as never)
  on('process.run', () => ({ value: { exitCode: 0, stdout: 'main\n', stderr: '' } }) as never)
  on('session.start', () => ({ cwd: '/repo' }))
  on('session.end', () => ({ sessionId: 's1' }) as never)
  on('turn.step', async function* () {
    const { read = 0, write = 0, fresh = 300, ttl, model = 'claude-opus-5-5' } = usage
    return {
      turnId: 't',
      index: 0,
      answer: '',
      toolUses: [],
      stopReason: 'end_turn',
      usage: {
        input_tokens: fresh,
        output_tokens: 10,
        cache_read_input_tokens: read,
        cache_creation_input_tokens: write,
        ...(ttl && write > 0 ? { ephemeral_5m_input_tokens: ttl === '5m' ? write : 0, ephemeral_1h_input_tokens: ttl === '1h' ? write : 0 } : {}),
        model,
      },
    }
  } as never)
  await $.session.start({ cwd: '/repo', surface: 'terminal' } as never)

  const step = async (u: Usage, agentId?: string) => {
    usage = u
    const stream = $.turn.step({ turnId: 't', index: 0, model: 'claude-opus-5-5', ...(agentId ? { agentId } : {}) } as never)
    for await (const _ of stream);
  }
  const row = async () => {
    const ui = await $.ui.mount({ plugin: 'statusline', surface: 'terminal', component: 'AbovePrompt', props: {} as never })
    const texts = (await ui.findAll({ type: 'Text' })).map((t: { text: string }) => t.text)
    const at = texts.indexOf('cache')
    return at === -1 ? undefined : texts.slice(at).join(' ')
  }
  return { clock, step, row }
}

test('shows no cache row before the first cached request', async ($, on) => {
  const { step, row } = await cacheSession($, on)
  expect(await row()).toBeUndefined()
  await step({ fresh: 900 })
  expect(await row()).toBeUndefined()
})

test('counts a 5-minute cache down in seconds from the request start, then says what expiry costs', async ($, on) => {
  const { clock, step, row } = await cacheSession($, on)
  await step({ write: 52_000, ttl: '5m' })
  expect(await row()).toContain('5:00 / 5m')
  expect(await row()).toContain('0% from cache')
  expect(await row()).toContain('warm, keep going')

  await step({ read: 52_000, write: 1_000 })
  await clock.advance(4 * 60_000 + 18_000)
  expect(await row()).toContain('0:42 / 5m')
  expect(await row()).toContain('98% from cache')
  expect(await row()).toContain('send a message to keep 53k warm')

  await clock.advance(60_000)
  expect(await row()).toContain('expired')
  expect(await row()).toContain('next message re-saves 53k tokens')
  expect(await row()).not.toContain('/compact')
})

test('takes the 1-hour lifetime from the request and suggests /compact for a large expired prompt', async ($, on) => {
  const { clock, step, row } = await cacheSession($, on)
  await step({ write: 150_000, ttl: '1h' })
  expect(await row()).toContain('60m / 1h')

  await clock.advance(42 * 60_000)
  expect(await row()).toContain('18m / 1h')

  await step({ read: 150_000, write: 1_000 })
  expect(await row()).toContain('60m / 1h')

  await clock.advance(61 * 60_000)
  expect(await row()).toContain('next message re-saves 151k tokens · /compact first')
})

test('names why a request re-saved the prompt', async ($, on) => {
  const { step, row } = await cacheSession($, on)
  await step({ write: 80_000, ttl: '5m' })
  await step({ write: 80_000, ttl: '5m', model: 'claude-sonnet-5-5' })
  expect(await row()).toContain('re-saved: model changed')

  await step({ write: 80_000, ttl: '5m', model: 'claude-sonnet-5-5' })
  expect(await row()).toContain('re-saved: prompt prefix changed')

  await step({ read: 80_000, write: 500, model: 'claude-sonnet-5-5' })
  expect(await row()).toContain('warm, keep going')
})

test('ignores subagent requests, keeps the row through a reload and starts over on /clear', async ($, on) => {
  const { step, row } = await cacheSession($, on)
  await step({ write: 30_000, ttl: '5m' }, 'agent-1')
  expect(await row()).toBeUndefined()

  await step({ write: 30_000, ttl: '5m' })
  expect(await row()).toContain('5:00 / 5m')

  // a reload of the plugin raises session.start again: the row stays
  await $.session.start({ cwd: '/repo', surface: 'terminal' } as never)
  expect(await row()).toContain('5:00 / 5m')

  await $.session.end({ reason: 'clear' } as never)
  expect(await row()).toBeUndefined()
})
