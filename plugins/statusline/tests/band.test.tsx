import { expect, test } from 'claude-code/testing'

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
