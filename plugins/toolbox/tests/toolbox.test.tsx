import { describe, expect, mock, test } from 'claude-code/testing'
import type { TestBody } from 'claude-code/testing'
import type { On } from 'claude-code'

import { movesFactory } from '../hooks/factory'
import { flowchart } from '../hooks/flowchart'
import { sequence } from '../hooks/sequence'

const SURFACES = ['terminal', 'desktop'] as const

const ENGINE = { type: 'Box', props: { key: 'engine' }, children: [{ type: 'Text', props: {}, children: ['engine'] }] }

const EDIT = {
  tool_use_id: 'toolu_1',
  tool: 'Edit',
  input: { file_path: 'D:\\Repo\\a.ts', old_string: 'a', new_string: 'b' },
  isRunning: false,
  isErrored: false,
  isInterrupted: false,
  output: {
    structuredPatch: [{ oldStart: 1, oldLines: 1, newStart: 1, newLines: 1, lines: ['-a', '+b'] }],
  },
}

function setup(on: On) {
  on('ui.render', () => ENGINE as never)
  mock.store(on)
}

const BAND = { component: 'AbovePrompt', props: { hasSurvey: false } as never } as const

async function openToolbox($: Parameters<TestBody>[0]) {
  const footer = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'SessionMode', props: { modes: [] } as never })
  await footer.press({ key: 'open-toolbox' })
  return $.ui.mount({ plugin: 'toolbox', surface: 'terminal', ...BAND })
}

async function turnOff($: Parameters<TestBody>[0]) {
  const band = await openToolbox($)
  await band.press({ key: 'claudeTail' })
  await band.unmount()
}

test('the toggle flips the label', async ($, on) => {
  setup(on)

  const band = await openToolbox($)
  expect((await band.find({ key: 'claudeTail' }))?.text).toContain('On')

  await band.press({ key: 'claudeTail' })
  expect((await band.find({ key: 'claudeTail' }))?.text).toContain('Off')
})

test('off leaves every transcript row to the engine', async ($, on) => {
  setup(on)
  await turnOff($)

  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'ToolUse', props: EDIT as never })
  expect(await ui.find({ key: 'engine' })).toBeDefined()
})

test('on draws a tool call as one line with its summary and +/- counts', async ($, on) => {
  setup(on)

  for (const surface of SURFACES) {
    const ui = await $.ui.mount({ plugin: 'toolbox', surface, component: 'ToolUse', props: EDIT as never })
    const texts = (await ui.findAll({ type: 'Text' })).map(t => t.text).join('')
    expect(texts).toContain('Edit')
    expect(texts).toContain('D:\\Repo\\a.ts')
    expect(texts).toContain('+1')
    expect(texts).toContain('-1')
    expect(texts).toContain('✓')
  }
})

test('on names the skill a Skill call invoked', async ($, on) => {
  setup(on)

  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'ToolUse', props: { tool: 'Skill', input: { skill: 'engineering:tdd' } } as never })
  expect((await ui.findAll({ type: 'Text' })).map(t => t.text).join('')).toContain('engineering:tdd')
})

test('on shows how long a call took', async ($, on) => {
  setup(on)
  const clock = mock.clock(on)
  on('tool.call', async () => {
    await clock.advance(12_000)
    return { result: { text: 'ok' } } as never
  })

  await $.tool.call({ tool: 'Read', file_path: 'a.md', tool_use_id: 'toolu_1' } as never)

  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'ToolUse', requestId: 'toolu_1', props: EDIT as never })
  const texts = (await ui.findAll({ type: 'Text' })).map(t => t.text).join('')
  expect(texts).toContain('· 12.0s')
})

test('a completed turn shows API output tokens beside its own Claude header', async ($, on) => {
  setup(on)
  on('turn.start', (_, e) => ({ turnId: e.turnId }))
  on('session.append', (_, e, next) => next(e))
  on('turn.complete', (_, e) => ({ text: e.answer, usage: e.usage }))

  await $.turn.start({ turnId: 'turn-1', text: 'hello' })
  const props = { text: 'answer', isFirstOfReply: true }
  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'AssistantMessage', requestId: 'message-1', props })
  expect((await ui.findAll({ type: 'Text' })).map(t => t.text).join('')).not.toContain('output tokens')

  await $.session.append({ door: 'response', uuid: 'message-1', origin: { kind: 'model', model: 'claude-opus-5-5' }, message: { type: 'assistant', role: 'assistant', content: [{ type: 'text', text: 'answer' }] } } as never)
  await $.turn.complete({ turnId: 'turn-1', answer: 'answer', durationMs: 12_340, reason: 'answer', isAborted: false, usage: { model: 'claude-opus-5-5', input_tokens: 500, output_tokens: 1234, cache_read_input_tokens: 20, cache_creation_input_tokens: 0 } })

  const texts = (await ui.findAll({ type: 'Text' })).map(t => t.text).join('')
  expect(texts).toContain('Claude · 12.3s · 1,234 output tokens · 4% cache')
})

test('working headers stay purple while only the final reply turns green', async ($, on) => {
  setup(on)
  on('turn.start', (_, e) => ({ turnId: e.turnId }))
  on('session.append', (_, e, next) => next(e))
  on('turn.complete', (_, e) => ({ text: e.answer }))

  await $.turn.start({ turnId: 'turn-1', text: 'hello' })
  const row = (uuid: string) => $.session.append({ door: 'response', uuid, origin: { kind: 'model', model: 'claude-opus-5-5' }, message: { type: 'assistant', role: 'assistant', content: [{ type: 'text', text: uuid }] } } as never)
  await row('progress')
  const mounted = []
  for (const surface of SURFACES) {
    const progress = await $.ui.mount({ plugin: 'toolbox', surface, component: 'AssistantMessage', requestId: 'progress', props: { text: 'checking', isFirstOfReply: true } })
    expect((await progress.findAll({ type: 'Text', text: '▌ Claude › working' })).find(t => t.props.color)?.props.color).toBe('#bb9af7')
    const final = await $.ui.mount({ plugin: 'toolbox', surface, component: 'AssistantMessage', requestId: 'final', props: { text: 'done', isFirstOfReply: true } })
    mounted.push({ progress, final })
  }

  await row('final')
  for (const { final } of mounted) {
    expect((await final.findAll({ type: 'Text', text: '▌ Claude › working' })).find(t => t.props.color)?.props.color).toBe('#bb9af7')
  }
  await $.turn.complete({ turnId: 'turn-1', answer: 'done', durationMs: 1200, reason: 'answer', isAborted: false })
  await $.turn.start({ turnId: 'turn-2', text: 'next' })
  for (const { progress, final } of mounted) {
    expect((await progress.findAll({ type: 'Text', text: '▌ Claude › working' })).find(t => t.props.color)?.props.color).toBe('#bb9af7')
    expect((await final.findAll({ type: 'Text', text: '▌ Claude' })).find(t => t.props.color)?.props.color).toBe('#9ece6a')
    expect(await final.find({ type: 'Text', text: '▌ Claude › working' })).toBeUndefined()
    expect((await progress.findAll({ type: 'Text' })).map(t => t.text).join('')).not.toContain('1.2s')
    expect((await final.findAll({ type: 'Text' })).map(t => t.text).join('')).toContain('1.2s')
  }
})

test('terminal block IDs resolve progress state and final metrics from stored message UUIDs', async ($, on) => {
  setup(on)
  on('turn.start', (_, e) => ({ turnId: e.turnId }))
  on('session.append', (_, e, next) => next(e))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  const progressId = 'ab6aeec7-3710-4f9d-b86c-22a2cdd9eb17'
  const finalId = '8c18f316-3045-4a83-9bd0-ec95c0875d81'
  const row = (uuid: string) => $.session.append({ door: 'response', uuid, origin: { kind: 'model', model: 'claude-opus-5-5' }, message: { type: 'assistant', role: 'assistant', content: [{ type: 'text', text: 'text' }] } } as never)
  const header = (requestId: string) => $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'AssistantMessage', requestId, props: { text: 'text', isFirstOfReply: true } })

  await $.turn.start({ turnId: 'turn-1', text: 'hello' })
  await row(progressId)
  const progress = await header('ab6aeec7-3710-4f9d-b86c-000000000000')
  expect((await progress.findAll({ type: 'Text', text: '▌ Claude › working' })).find(t => t.props.color)?.props.color).toBe('#bb9af7')
  await row(finalId)
  const final = await header('8c18f316-3045-4a83-9bd0-000000000000')
  await $.turn.complete({ turnId: 'turn-1', answer: 'done', durationMs: 1200, reason: 'answer', isAborted: false })
  expect((await final.findAll({ type: 'Text', text: '▌ Claude' })).find(t => t.props.color)?.props.color).toBe('#9ece6a')
  expect((await final.findAll({ type: 'Text' })).map(t => t.text).join('')).toContain('Claude · 1.2s')
  expect((await progress.findAll({ type: 'Text', text: '▌ Claude › working' })).find(t => t.props.color)?.props.color).toBe('#bb9af7')
  const desktop = await $.ui.mount({ plugin: 'toolbox', surface: 'desktop', component: 'AssistantMessage', requestId: finalId, props: { text: 'done', isFirstOfReply: true } })
  expect((await desktop.findAll({ type: 'Text' })).map(t => t.text).join('')).toContain('Claude · 1.2s')
})

test('a summary header is working even without live turn state', async ($, on) => {
  setup(on)
  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'AssistantMessage', props: { text: 'checking', isFirstOfReply: true, isSummary: true } })
  expect((await ui.findAll({ type: 'Text', text: '▌ Claude › working' })).find(t => t.props.color)?.props.color).toBe('#bb9af7')
})

test('a refused turn names its category in the header', async ($, on) => {
  setup(on)
  on('turn.start', (_, e) => ({ turnId: e.turnId }))
  on('session.append', (_, e, next) => next(e))
  on('turn.complete', (_, e) => ({ text: e.answer }))

  await $.turn.start({ turnId: 'turn-1', text: 'hello' })
  await $.session.append({ door: 'response', uuid: 'message-1', origin: { kind: 'model', model: 'claude-opus-5-5' }, message: { type: 'assistant', role: 'assistant', content: [{ type: 'text', text: 'no' }] } } as never)
  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'AssistantMessage', requestId: 'message-1', props: { text: 'no', isFirstOfReply: true } })
  await $.turn.complete({ turnId: 'turn-1', answer: 'no', durationMs: 800, reason: 'refusal', isAborted: false, refusal: { category: 'cyber', explanation: null } } as never)

  const texts = (await ui.findAll({ type: 'Text' })).map(t => t.text).join('')
  expect(texts).toContain('Claude · 0.8s · ⚠ refused (cyber)')
  expect(texts).not.toContain('cache')
})

test('a summary block keeps its summary mark', async ($, on) => {
  setup(on)

  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'AssistantMessage', props: { text: 'checked the tests', isFirstOfReply: false, isSummary: true } })
  expect(await ui.find({ type: 'Text', text: '· summary' })).toBeDefined()
})

test('metrics stay on the matching turn and omit missing usage', async ($, on) => {
  setup(on)
  on('turn.start', (_, e) => ({ turnId: e.turnId }))
  on('session.append', (_, e, next) => next(e))
  on('turn.complete', (_, e) => ({ text: e.answer, usage: e.usage }))

  const row = (uuid: string, text: string, agentId?: string) => $.session.append({ door: 'response', uuid, agentId, origin: { kind: 'model', model: 'claude-opus-5-5' }, message: { type: 'assistant', role: 'assistant', content: [{ type: 'text', text }] } } as never)
  const header = (requestId: string, isFirstOfReply = true) => $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'AssistantMessage', requestId, props: { text: requestId, isFirstOfReply } })
  const textOf = async (ui: Awaited<ReturnType<typeof header>>) => (await ui.findAll({ type: 'Text' })).map(t => t.text).join('')
  const complete = (turnId: string, durationMs: number, outputTokens?: number, reason = 'answer') => $.turn.complete({ turnId, durationMs, answer: 'done', isAborted: reason === 'aborted', reason, ...(outputTokens === undefined ? {} : { usage: { model: 'claude-opus-5-5', input_tokens: 99, output_tokens: outputTokens, cache_read_input_tokens: 0, cache_creation_input_tokens: 0 } }) } as never)

  await $.turn.start({ turnId: 'first', text: 'one' })
  await row('intermediate', 'working')
  await row('subagent', 'subagent answer', 'agent-1')
  await row('final', 'done')
  const intermediate = await header('intermediate')
  const final = await header('final')
  const subagent = await header('subagent')
  await complete('first', 4200, 42)
  expect(await textOf(final)).toContain('Claude · 4.2s · 42 output tokens')
  expect(await textOf(intermediate)).not.toContain('output tokens')
  expect(await textOf(subagent)).not.toContain('output tokens')

  await $.turn.start({ turnId: 'second', text: 'two' })
  await row('second-message', 'another')
  const second = await header('second-message')
  await complete('second', 3100)
  expect(await textOf(second)).toContain('Claude · 3.1s')
  expect(await textOf(second)).not.toContain('output tokens')
  expect(await textOf(final)).toContain('42 output tokens')

  await $.turn.start({ turnId: 'third', text: 'three' })
  await row('aborted', 'partial')
  const aborted = await header('aborted')
  await complete('third', 1000, 12, 'aborted')
  expect(await textOf(aborted)).toContain('Claude · 1.0s · 12 output tokens · 0% cache · ⊘ interrupted')
  await final.unmount()
  expect(await textOf(await header('final', false))).not.toContain('42 output tokens')
})

test('on draws a task notification under a Task label with its status', async ($, on) => {
  setup(on)

  const props = { text: 'Agent "Explore" finished', origin: { kind: 'task-notification' }, task: { status: 'completed', durationMs: 4200 }, isExpanded: false }
  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'UserMessage', props: props as never })
  const texts = (await ui.findAll({ type: 'Text' })).map(t => t.text).join('')
  expect(texts).toContain('▌ Task')
  expect(texts).toContain('Agent "Explore" finished')
  expect(texts).toContain('✓')
  expect(texts).toContain('4.2s')
})

test('the diffs toggle hides the edit diff', async ($, on) => {
  setup(on)
  const band = await openToolbox($)
  await band.press({ key: 'diffs' })

  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'ToolResult', props: EDIT as never })
  expect(await ui.find({ type: 'Code' })).toBeUndefined()
})

test('the outputs toggle shows the tail of a shell call, stderr included', async ($, on) => {
  setup(on)
  const band = await openToolbox($)
  await band.press({ key: 'outputs' })

  const stdout = Array.from({ length: 12 }, (_, i) => `line ${i + 1}`).join('\n')
  const props = { tool_use_id: 'toolu_2', tool: 'Bash', output: { stdout, stderr: 'boom' }, isErrored: false }
  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'ToolResult', props: props as never })
  const texts = (await ui.findAll({ type: 'Text' })).map(t => t.text)
  expect(texts).toContain('… +2 lines above')
  expect(texts).toContain('line 12')
  expect(texts).not.toContain('line 2')
  expect(texts).toContain('boom')
})

test('on draws an edit result as a unified diff', async ($, on) => {
  setup(on)

  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'ToolResult', props: EDIT as never })
  const code = await ui.find({ type: 'Code' })
  expect(code?.props.source).toBe('@@ -1,1 +1,1 @@\n-a\n+b')
})

test('on draws the typed prompt under a You label', async ($, on) => {
  setup(on)

  const props = { text: 'hello', origin: { kind: 'composer' }, isExpanded: false }
  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'UserMessage', props: props as never })
  const texts = (await ui.findAll({ type: 'Text' })).map(t => t.text)
  expect(texts).toContain('▌ You')
  expect(texts).toContain('hello')
})

test('a new session restores the toggle from the store', async ($, on) => {
  on('ui.render', () => ENGINE as never)
  on('session.start', () => ({ cwd: 'D:\\Repo' }) as never)
  on('command.register', (_, e) => ({ value: { command: e.name } }) as never)
  mock.store(on, { settings: { claudeTail: false } })

  await $.session.start({ cwd: 'D:\\Repo', surface: 'terminal' } as never)

  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'ToolUse', props: EDIT as never })
  expect(await ui.find({ key: 'engine' })).toBeDefined()
})

test('Pro View is on in a fresh session with nothing stored', async ($, on) => {
  setup(on)
  on('session.start', () => ({ cwd: 'D:\\Repo' }) as never)
  on('command.register', (_, e) => ({ value: { command: e.name } }) as never)
  await $.session.start({ cwd: 'D:\\Repo', surface: 'terminal' } as never)

  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'ToolUse', props: EDIT as never })
  expect(await ui.find({ key: 'engine' })).toBeUndefined()
})

test('the footer button shows the toolbox above the prompt, a second press hides it', async ($, on) => {
  setup(on)

  const footer = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'SessionMode', props: { modes: [] } as never })
  const band = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', ...BAND })
  expect(await band.find({ key: 'claudeTail' })).toBeUndefined()

  await footer.press({ key: 'open-toolbox' })
  expect(await band.find({ key: 'claudeTail' })).toBeDefined()
  expect(await band.find({ key: 'engine' })).toBeDefined()

  await footer.press({ key: 'open-toolbox' })
  expect(await band.find({ key: 'claudeTail' })).toBeUndefined()
})

test('on draws markdown in the Tokyo Night colors', async ($, on) => {
  setup(on)

  const text = [
    '# Title',
    'Run `npm test` and see [docs](https://example.com) for **more**.',
    '- item',
    '```ts',
    'const a = 1',
    '```',
    '| a | b |',
    '|---|---|',
    '| 1 | 2 |',
  ].join('\n')

  for (const surface of SURFACES) {
    const ui = await $.ui.mount({ plugin: 'toolbox', surface, component: 'AssistantMessage', props: { text, isFirstOfReply: true } as never })
    expect((await ui.find({ type: 'Text', text: /^Title$/ }))?.props.color).toBe('#e0af68')
    expect((await ui.find({ type: 'Text', text: /^npm test$/ }))?.props.color).toBe('#bb9af7')
    expect((await ui.find({ type: 'Link' }))?.props.href).toBe('https://example.com')
    expect(await ui.find({ type: 'Text', text: '•' })).toBeDefined()
    expect((await ui.find({ type: 'Code' }))?.props.source).toBe('const a = 1')
    expect((await ui.find({ type: 'Markdown' }))?.props.text).toBe('| a | b |\n|---|---|\n| 1 | 2 |')
  }
})

test('on draws plain and mermaid blocks with their own colors on a code background', async ($, on) => {
  setup(on)

  const text = [
    '```mermaid',
    'participant SrvA as Server A',
    'SrvA->>Redis: GET "listă"',
    '```',
    '```text',
    'SafService.<metodă>   SafService.cs:18',
    '```',
  ].join('\n')

  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'AssistantMessage', props: { text, isFirstOfReply: true } as never })
  expect(await ui.find({ type: 'Code' })).toBeUndefined()
  expect((await ui.findAll({ type: 'Box' })).some(box => box.props.backgroundColor === '#1f2335')).toBe(true)
  expect((await ui.find({ type: 'Text', text: /^mermaid$/ }))?.props.color).toBe('#565f89')
  expect((await ui.find({ type: 'Text', text: /^participant$/ }))?.props.color).toBe('#bb9af7')
  expect((await ui.find({ type: 'Text', text: /^SrvA$/ }))?.props.color).toBe('#7aa2f7')
  expect((await ui.find({ type: 'Text', text: /^->>$/ }))?.props.color).toBe('#ff9e64')
  expect((await ui.find({ type: 'Text', text: /^"listă"$/ }))?.props.color).toBe('#9ece6a')
  expect((await ui.find({ type: 'Text', text: /^SafService\.<metodă>$/ }))?.props.color).toBe('#7aa2f7')
  expect((await ui.find({ type: 'Text', text: /^SafService\.cs:18$/ }))?.props.color).toBe('#7dcfff')
})

test('on colors a diff block by line, even a hand-cut one', async ($, on) => {
  setup(on)

  const text = ['```diff', '--- a/x.md', '+++ b/x.md', '@@ -32,8 +32,8 @@', ' kept', '-removed', '+added', '```'].join('\n')

  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'AssistantMessage', props: { text, isFirstOfReply: true } as never })
  expect(await ui.find({ type: 'Code' })).toBeUndefined()
  expect((await ui.find({ type: 'Text', text: '--- a/x.md' }))?.props.color).toBe('#565f89')
  expect((await ui.find({ type: 'Text', text: '+++ b/x.md' }))?.props.color).toBe('#565f89')
  expect((await ui.find({ type: 'Text', text: '@@ -32,8 +32,8 @@' }))?.props.color).toBe('#7dcfff')
  expect((await ui.find({ type: 'Text', text: ' kept' }))?.props.color).toBe('#c0caf5')
  expect((await ui.find({ type: 'Text', text: '-removed' }))?.props.color).toBe('#f7768e')
  expect((await ui.find({ type: 'Text', text: '+added' }))?.props.color).toBe('#9ece6a')
})

const DIAGRAM = [
  'sequenceDiagram',
  '    participant Client',
  '    participant SrvA as Server A (InMemory)',
  '    participant Redis',
  '    participant SrvB as Server B (InMemory)',
  '    participant DB',
  '    Client->>SrvA: ClearCache(tenantX)',
  '    SrvA->>Redis: GET listă, SET listă',
  '    Note over SrvA: NU își golește memoria acum',
  '    loop timer la 30s, pe fiecare server',
  '        SrvB->>Redis: GET listă',
  '        SrvB->>SrvB: TryRemove / reset cache tenantX',
  '    end',
  '    SrvB->>DB: cache gol → reîncarcă metadate',
  '    SrvB-->>Client: rezultat',
].join('\n')

test('sequence draws lifelines, arrows both ways, a self call, a note and a block', () => {
  const rows = sequence(DIAGRAM, 120)
  const lines = (rows ?? []).map(row => row.map(s => s.text).join(''))

  expect(lines[0]).toContain('Server A (InMemory)')
  expect(lines.some(line => /├─+▶/.test(line))).toBe(true)
  expect(lines.some(line => /◀╌+┤/.test(line))).toBe(true)
  expect(lines.some(line => line.includes('├─┐'))).toBe(true)
  expect(lines.some(line => line.startsWith('┌ loop timer la 30s'))).toBe(true)
  expect(lines.some(line => line.startsWith('└ end'))).toBe(true)
  expect(rows?.flat().find(s => s.text.includes('NU își golește'))?.color).toBe('#e0af68')
})

test('sequence leaves what it does not draw, or does not fit, to the highlighter', () => {
  expect(sequence('flowchart LR\n  A --> B', 120)).toBeUndefined()
  expect(sequence(DIAGRAM, 40)).toBeUndefined()
})

test('on draws a mermaid sequenceDiagram as a diagram, not as Code', async ($, on) => {
  setup(on)

  const text = ['```mermaid', DIAGRAM, '```'].join('\n')
  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'AssistantMessage', props: { text, isFirstOfReply: true } as never, viewport: { columns: 160, rows: 40 } } as never)
  expect(await ui.find({ type: 'Code' })).toBeUndefined()
  expect((await ui.find({ type: 'Text', text: /^Client$/ }))?.props.bold).toBe(true)
})

const FLOW = [
  'flowchart TD',
  '    A[scrie testul] --> B[rulează]',
  '    B --> C{trece?}',
  '    C -->|nu| D[repară codul] --> B',
  '    C -->|da| E([commit])',
].join('\n')

test('flowchart draws boxes, a decision, labelled edges and arrowheads in the palette', () => {
  const rows = flowchart(FLOW)
  const lines = (rows ?? []).map(row => row.map(s => s.text).join(''))

  expect(lines.some(line => line.includes('│scrie testul│'))).toBe(true)
  expect(lines.some(line => line.includes('trece?'))).toBe(true)
  expect(lines.some(line => line.includes('◇'))).toBe(true)
  expect(lines.some(line => line.includes('da'))).toBe(true)
  expect(lines.every(line => !line.includes('\x1b'))).toBe(true)
  expect(lines[lines.length - 1]?.trim()).toMatch(/^└─+┘$/)
  expect(rows?.flat().find(s => s.text.includes('rulează'))?.color).toBe('#c0caf5')
  expect(rows?.flat().find(s => s.text.includes('▼'))?.color).toBe('#ff9e64')
})

test('flowchart reads past an init directive and comments above the header', () => {
  expect(flowchart(`%%{init: {"theme": "base"}}%%\n%% note\n\n${FLOW}`)).toBeDefined()
})

test('flowchart leaves other diagrams to the highlighter', () => {
  expect(flowchart('sequenceDiagram\n  A->>B: hi')).toBeUndefined()
})

test('a flowchart too wide for the viewport stays as source, with the reason on its label', async ($, on) => {
  setup(on)

  const text = ['```mermaid', FLOW, '```'].join('\n')
  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'AssistantMessage', props: { text, isFirstOfReply: true } as never, viewport: { columns: 30, rows: 40 } } as never)
  expect((await ui.findAll({ type: 'Text' })).some(node => /^mermaid · too wide to draw \(\d+ > \d+ columns\)$/.test(node.text))).toBe(true)
  expect((await ui.find({ type: 'Text', text: /^flowchart$/ }))?.props.color).toBe('#bb9af7')
})

test('on draws a mermaid flowchart as a diagram, not as Code', async ($, on) => {
  setup(on)

  const text = ['```mermaid', FLOW, '```'].join('\n')
  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'AssistantMessage', props: { text, isFirstOfReply: true } as never, viewport: { columns: 160, rows: 40 } } as never)
  expect(await ui.find({ type: 'Code' })).toBeUndefined()
  expect(await ui.find({ type: 'Text', text: /^flowchart$/ })).toBeUndefined()
  expect((await ui.findAll({ type: 'Text' })).some(node => node.text.includes('scrie testul'))).toBe(true)
})

const EXTRA_DIAGRAMS = [
  ...['stateDiagram', 'stateDiagram-v2'].map(header => ({
    header,
    source: `${header}\n  [*] --> Idle\n  Idle --> Running: start\n  Running --> [*]`,
    fragments: ['Idle', 'Running', 'start', '▼'],
  })),
  {
    header: 'classDiagram',
    source: 'classDiagram\n  class Animal {\n    +String name\n    +speak()\n  }\n  class Dog\n  Animal <|-- Dog',
    fragments: ['Animal', 'Dog', '+name: String', '+speak', '△'],
  },
  {
    header: 'erDiagram',
    source: 'erDiagram\n  CUSTOMER ||--o{ ORDER : places\n  CUSTOMER {\n    int id PK\n    string name\n  }\n  ORDER {\n    int id PK\n  }',
    fragments: ['CUSTOMER', 'ORDER', 'PK int id', 'string name', 'places', '○╟'],
  },
]

for (const { header, source, fragments } of EXTRA_DIAGRAMS) {
  test(`${header} draws its labels and relationships without ANSI escapes`, () => {
    const rows = flowchart(source)
    expect(rows).toBeDefined()
    const drawing = (rows ?? []).map(row => row.map(s => s.text).join('')).join('\n')
    for (const fragment of fragments) expect(drawing).toContain(fragment)
    expect(drawing).not.toContain('\x1b')
    expect(rows?.flat().some(s => s.color === '#c0caf5')).toBe(true)
  })

  for (const installed of [false, true]) {
    test(`on draws ${header} on both surfaces with mermaid-ascii installed=${installed}, without invoking it`, async ($, on) => {
      setup(on)
      const runs = machine(on, { installed })
      for (const surface of SURFACES) {
        const text = ['```mermaid', source, '```'].join('\n')
        const ui = await $.ui.mount({ plugin: 'toolbox', surface, component: 'AssistantMessage', props: { text, isFirstOfReply: true } as never, viewport: { columns: 160, rows: 40 } } as never)
        const drawing = (await ui.findAll({ type: 'Text' })).map(node => node.text).join('\n')
        for (const fragment of fragments) expect(drawing).toContain(fragment)
        expect(await ui.find({ type: 'Text', text: new RegExp(`^${header}$`) })).toBeUndefined()
        expect(await ui.find({ type: 'Code' })).toBeUndefined()
        await ui.unmount()
      }
      expect(runs).toHaveLength(0)
    })
  }

  test(`${header} too wide for the viewport stays as source with a width label`, async ($, on) => {
    setup(on)
    const text = ['```mermaid', source, '```'].join('\n')
    const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'AssistantMessage', props: { text, isFirstOfReply: true } as never, viewport: { columns: 8, rows: 40 } } as never)
    expect((await ui.findAll({ type: 'Text' })).some(node => /^mermaid · too wide to draw \(\d+ > \d+ columns\)$/.test(node.text))).toBe(true)
    expect(await ui.find({ type: 'Text', text: new RegExp(`^${header}$`) })).toBeDefined()
  })
}

const GROOFF = '┌─────┐\n│ API │\n└──┬──┘\n   ▼\n┌─────┐\n│ log │\n└─────┘\n'

function machine(on: On, { installed }: { installed: boolean }) {
  const runs: string[][] = []
  on('process.run' as never, ((_$: unknown, e: { argv: string[] }) => {
    runs.push(e.argv)
    if (e.argv[0] === 'uname') return { value: { exitCode: 0, stdout: 'Linux x86_64\n', stderr: '' } }
    if (e.argv[0] === 'mermaid-ascii' && !installed) return { deny: 'not found' }
    if (e.argv[0] === 'mermaid-ascii' && e.argv[1] === '--help') return { value: { exitCode: 0, stdout: 'Usage', stderr: '' } }
    if (e.argv[0] === 'mermaid-ascii') return { value: { exitCode: 0, stdout: GROOFF, stderr: '' } }
    return { value: { exitCode: 0, stdout: '', stderr: '' } }
  }) as never)
  on('fs.exists' as never, (() => ({ value: false })) as never)
  on('env.get' as never, ((_$: unknown, e: { name: string }) => ({ value: e.name === 'HOME' ? '/home/u' : undefined })) as never)
  return runs
}

test('with mermaid-ascii installed, a flowchart is drawn by it, once per source', async ($, on) => {
  setup(on)
  const runs = machine(on, { installed: true })

  const text = ['```mermaid', 'flowchart TD', '  A[API] --> B[log]', '```'].join('\n')
  const props = { text, isFirstOfReply: true } as never
  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'AssistantMessage', props, viewport: { columns: 160, rows: 40 } } as never)
  expect((await ui.findAll({ type: 'Text' })).find(node => node.text === '▼' && node.props.color)?.props.color).toBe('#ff9e64')
  expect((await ui.findAll({ type: 'Text' })).some(node => node.text === 'API')).toBe(true)
  expect((await ui.findAll({ type: 'Text' })).some(node => /grooff|ms/.test(node.text))).toBe(false)

  await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'AssistantMessage', props, viewport: { columns: 160, rows: 40 } } as never)
  expect(runs.filter(argv => argv[0] === 'mermaid-ascii' && argv[1] === '-f')).toHaveLength(1)
})

test('without mermaid-ascii, a flowchart falls back to the built-in renderer', async ($, on) => {
  setup(on)
  machine(on, { installed: false })

  const text = ['```mermaid', FLOW, '```'].join('\n')
  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'AssistantMessage', props: { text, isFirstOfReply: true } as never, viewport: { columns: 160, rows: 40 } } as never)
  expect((await ui.findAll({ type: 'Text' })).some(node => node.text.includes('scrie testul'))).toBe(true)
})

test('the Setup tab offers to install a missing tool and downloads its release', async ($, on) => {
  setup(on)
  const runs = machine(on, { installed: false })

  const band = await openToolbox($)
  await band.press({ key: 'tab-setup' })
  expect((await band.find({ key: 'setup-install-mermaid-ascii' }))?.text).toContain('Install')

  await band.press({ key: 'setup-install-mermaid-ascii' })
  const curl = runs.find(argv => argv[0] === 'curl')
  expect(curl?.at(-1)).toBe('https://github.com/AlexanderGrooff/mermaid-ascii/releases/latest/download/mermaid-ascii_Linux_x86_64.tar.gz')
  expect(runs.some(argv => argv[0] === 'tar' && argv.includes('mermaid-ascii'))).toBe(true)
})

test('the Setup tab shows an installed tool as installed', async ($, on) => {
  setup(on)
  machine(on, { installed: true })

  const band = await openToolbox($)
  await band.press({ key: 'tab-setup' })
  expect(await band.find({ key: 'setup-install-mermaid-ascii' })).toBeUndefined()
  expect((await band.findAll({ type: 'Text' })).some(node => node.text.includes('✓ installed'))).toBe(true)
})

test('on draws a typed slash command on one compact line', async ($, on) => {
  setup(on)

  const props = { text: '/media:watch https://example.com', origin: { kind: 'composer' }, isExpanded: false }
  const ui = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'UserMessage', props: props as never })
  const texts = (await ui.findAll({ type: 'Text' })).map(t => t.text)
  expect(texts).toContain('❯ /media:watch')
  expect(texts).toContain(' https://example.com')
  expect(texts).not.toContain('▌ You')
})

/* a stagecraft `waiting` record's item, as `swamp behavior run <factory> waiting --json` gives it */
const WAITING_ITEM = {
  key: 'issue-9', title: 'Filter the fleet', trackerRef: null, stage: 'showcase', cycle: 1,
  waiting: { since: '2026-11-07T10:00:00Z', exits: [
    { transition: 'approve', to: 'publishing', manual: false, gateIds: ['result-approval'] },
    { transition: 'reject', to: 'building', manual: true, gateIds: [] },
  ] },
  parked: [],
}
const PARKED_ITEM = {
  key: 'issue-12', title: null, trackerRef: null, stage: 'code-review', cycle: 3, waiting: null,
  parked: [{ kind: 'cycle-limit', transition: 'rework', to: 'building', count: 3, limit: 3, granted: 0 }],
}

/*
 * a swamp repo at /repo with the stagecraft factory dbh-factory, its waiting items and a studio whose serve prints
 * its address and runs until `stop`; less of it when asked
 */
function factoryRepo(on: On, has: { repo?: boolean; factory?: boolean; studio?: boolean; items?: unknown[] } = {}) {
  const { repo = true, factory = true, studio = true, items = [WAITING_ITEM] } = has
  const runs: string[][] = []
  let stop = () => {}
  const stopped = new Promise<void>(resolve => { stop = resolve })
  const json = (value: unknown) => ({ value: { exitCode: 0, stdout: JSON.stringify(value), stderr: '' } })
  const listing = (file: string | false) => ({ value: file ? { exitCode: 0, stdout: `${file}\n`, stderr: '' } : { exitCode: 2, stdout: '', stderr: 'No such file' } })
  on('process.run' as never, ((_$: unknown, e: { argv: string[] }) => {
    runs.push(e.argv)
    const [bin, ...args] = e.argv
    if (bin === 'sh' && e.argv[3] === 'sh') return { value: { exitCode: repo ? 0 : 1, stdout: repo ? '/repo' : '', stderr: '' } }
    if (bin === 'ls') return listing(args[0]?.endsWith('/factory') ? factory && 'dbh-factory.yaml' : studio && 'studio.yaml')
    if (bin !== 'swamp') return { value: { exitCode: 0, stdout: '', stderr: '' } }
    if (args.join(' ').startsWith('behavior run dbh-factory waiting')) {
      return json({ dataArtifacts: [{ name: 'waiting', attributes: { factory: 'dbh-factory', asOf: '', recheckBy: null, items, problems: [] } }] })
    }
    return json({})
  }) as never)
  on('process.spawn' as never, (async function* (_$: unknown, e: { argv: string[] }) {
    runs.push(['spawn', ...e.argv])
    yield { stream: 'stdout', text: '   Resolved   studio (@swamp/stagecraft/studio)\n              studio: http://127.0.0.1:4321/\n' }
    await stopped
    return { value: { code: 0, signal: null } }
  }) as never)
  on('session.start', () => ({ cwd: '/repo/web' }) as never)
  on('command.register', (_, e) => ({ value: { command: e.name } }) as never)
  on('prompt.submit' as never, ((_$: unknown, e: { text: string }) => { runs.push(['prompt', e.text]); return { drop: 'test' } }) as never)
  on('ui.toast' as never, (() => ({ value: undefined })) as never)
  return Object.assign(runs, { stop })
}

declare function setTimeout(callback: (...args: unknown[]) => void, ms?: number): unknown
const settle = async () => { for (let i = 0; i < 20; i++) await new Promise(resolve => setTimeout(resolve, 0)) }

test('the Factory toggle shows what waits on you above the prompt, with no decision buttons', async ($, on) => {
  setup(on)
  const runs = factoryRepo(on)
  await $.session.start({ cwd: '/repo/web', surface: 'terminal' } as never)

  const band = await openToolbox($)
  expect((await band.find({ key: 'factory' }))?.text).toContain('Off')
  expect((await band.findAll({ type: 'Text' })).some(node => node.text.includes('Factory · '))).toBe(false)

  await band.press({ key: 'factory' })
  await settle()
  const texts = (await band.findAll({ type: 'Text' })).map(node => node.text)
  expect(texts.some(text => text.includes('1 work item waits on you'))).toBe(true)
  expect(texts).toContain('issue-9')
  expect(texts.some(text => text.includes('showcase'))).toBe(true)
  expect(texts.some(text => text.includes('approve result-approval'))).toBe(true)
  expect(texts.some(text => text.includes('or reject'))).toBe(true)
  expect(runs.some(argv => argv[0] === 'swamp' && argv.slice(1, 4).join(' ') === 'behavior run dbh-factory' && argv.includes('waiting'))).toBe(true)
  expect((await band.findAll({ type: 'Button' })).some(node => /approve|reject/.test(String(node.props.key)))).toBe(false)
})

test('a factory where nothing waits on you says so', async ($, on) => {
  const { band } = await factoryOn($, on, { items: [] })
  const texts = (await band.findAll({ type: 'Text' })).map(node => node.text)
  expect(texts).toContain('dbh-factory')
  expect(texts.some(text => text.includes('nothing waits on you'))).toBe(true)
  expect(await band.find({ key: 'factory-build' })).toBeUndefined()
})

test('a work item parked at a cycle limit shows the limit', async ($, on) => {
  const { band } = await factoryOn($, on, { items: [PARKED_ITEM] })
  const texts = (await band.findAll({ type: 'Text' })).map(node => node.text)
  expect(texts).toContain('issue-12')
  expect(texts.some(text => text.includes('cycle limit on rework → building'))).toBe(true)
  expect(texts.some(text => text.includes('round 3'))).toBe(true)
})

test('Studio starts the repo\'s studio and links to it while it runs', async ($, on) => {
  const { band, runs } = await factoryOn($, on, {})
  await band.press({ key: 'factory-studio' })
  await settle()
  expect(runs.find(argv => argv[0] === 'spawn')).toEqual(['spawn', 'swamp', 'behavior', 'run', 'studio', 'serve', '--no-telemetry'])
  expect((await band.findAll({ type: 'Link' })).map(node => node.props.href)).toEqual(['http://127.0.0.1:4321/'])
  expect(await band.find({ key: 'factory-studio' })).toBeUndefined()

  runs.stop()
  await settle()
  expect(await band.findAll({ type: 'Link' })).toEqual([])
  expect(await band.find({ key: 'factory-studio' })).toBeDefined()
})

test('without a studio, the button asks Claude to create one', async ($, on) => {
  const { band, runs } = await factoryOn($, on, { studio: false })
  expect((await band.find({ key: 'factory-studio' }))?.text).toContain('Set up studio')
  await band.press({ key: 'factory-studio' })
  await settle()
  expect(runs.some(argv => argv[0] === 'spawn')).toBe(false)
  expect(runs.find(argv => argv[0] === 'prompt')?.[1]).toContain('@swamp/stagecraft/studio')
})

test('the band looks again after a swamp behavior or workflow run', () => {
  expect(movesFactory('swamp behavior run @swamp/stagecraft/work-item advance issue-9 --input transition=approve')).toBe(true)
  expect(movesFactory('swamp workflow run dbh-verify --input worktree=/tmp/wt')).toBe(true)
  expect(movesFactory('swamp data query \'name == "waiting"\'')).toBe(false)
})

test('with the toolbox closed, the Factory band stays above the prompt', async ($, on) => {
  on('ui.render', () => ENGINE as never)
  factoryRepo(on)
  mock.store(on, { settings: { factory: true } })
  await $.session.start({ cwd: '/repo/web', surface: 'terminal' } as never)
  await settle()

  const band = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', ...BAND })
  expect((await band.findAll({ type: 'Text' })).map(node => node.text)).toContain('issue-9')
  expect(await band.find({ key: 'claudeTail' })).toBeUndefined()
  expect(await band.find({ key: 'engine' })).toBeDefined()
})

async function factoryOn($: Parameters<TestBody>[0], on: On, has: Parameters<typeof factoryRepo>[1]) {
  on('ui.render', () => ENGINE as never)
  const runs = factoryRepo(on, has)
  mock.store(on, { settings: { factory: true } })
  await $.session.start({ cwd: '/repo/web', surface: 'terminal' } as never)
  await settle()
  return { runs, band: await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', ...BAND }) }
}

for (const repo of [true, false]) {
  test(`${repo ? 'a swamp repo without a factory' : 'a folder without swamp'} says no factory here and asks Claude to build one`, async ($, on) => {
    const { band, runs } = await factoryOn($, on, { repo, factory: false })
    const texts = (await band.findAll({ type: 'Text' })).map(node => node.text)
    expect(texts).toContain('No factory here')
    expect(texts.some(text => text.includes(repo ? 'has no factory' : 'not a swamp repo'))).toBe(true)
    expect(runs.some(argv => argv[0] === 'swamp')).toBe(false)

    await band.press({ key: 'factory-build' })
    const prompt = runs.find(argv => argv[0] === 'prompt')?.[1] ?? ''
    expect(prompt).toContain('stagecraft skill')
    expect(prompt).not.toContain('software-factory')
    expect(prompt.includes('swamp repo init')).toBe(!repo)
  })
}

describe('tool call groups', () => {
  const MODEL = { kind: 'model', model: 'claude-opus-5-5' }
  const use = (id: string, name: string, input: Record<string, unknown> = {}) => ({ type: 'tool_use', id, name, input })
  const call = (id: string, tool: string, input: Record<string, unknown> = {}, extra: Record<string, unknown> = {}) =>
    ({ tool_use_id: id, tool, input, isRunning: false, isErrored: false, isInterrupted: false, ...extra })

  function groups(on: On) {
    setup(on)
    on('turn.start', (_, e) => ({ turnId: e.turnId }))
    on('session.append', (_, e, next) => next(e))
  }

  const append = ($: Parameters<TestBody>[0], uuid: string, content: unknown[]) =>
    $.session.append({ door: 'response', uuid, origin: MODEL, message: { type: 'assistant', role: 'assistant', content } } as never)
  const row = ($: Parameters<TestBody>[0], props: ReturnType<typeof call>) =>
    $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'ToolUse', requestId: props.tool_use_id, props: props as never })
  const textOf = async (ui: { findAll: (q: { type: string }) => Promise<{ text: string }[]> }) => (await ui.findAll({ type: 'Text' })).map(t => t.text).join('')

  test('consecutive calls fold into one line under the first, saying what they did', async ($, on) => {
    groups(on)
    await $.turn.start({ turnId: 'turn-1', text: 'research' })
    await append($, 'm1', [use('a', 'WebSearch', { query: 'x' }), use('b', 'WebSearch', { query: 'y' })])
    await append($, 'm2', [use('c', 'Agent', { description: 'read reviews' }), use('d', 'Read', { file_path: 'a.ts' }), use('e', 'Read', { file_path: 'a.ts' })])

    const first = await textOf(await row($, call('a', 'WebSearch', { query: 'x' })))
    expect(first).toContain('▸ Searched the web 2 times, ran 1 agent and read 1 file')
    expect(first).not.toContain(' x')
    for (const id of ['b', 'c', 'd']) expect(await textOf(await row($, call(id, 'Read')))).toBe('')
  })

  test('a press unfolds the group into its rows, a second folds it', async ($, on) => {
    groups(on)
    await $.turn.start({ turnId: 'turn-1', text: 'go' })
    await append($, 'm1', [use('a', 'Bash', { command: 'ls' }), use('b', 'Grep', { pattern: 'todo' })])
    const first = await row($, call('a', 'Bash', { command: 'ls' }))
    const second = await row($, call('b', 'Grep', { pattern: 'todo' }))

    await first.press({ key: 'group-a' })
    expect(await textOf(first)).toContain('▾ Ran 1 command and searched once')
    expect(await textOf(first)).toContain('Bash ls')
    expect(await textOf(second)).toContain('Grep todo')

    await first.press({ key: 'group-a' })
    expect(await textOf(first)).not.toContain('Bash ls')
    expect(await textOf(second)).toBe('')
  })

  test('text from the model and a new turn each start a new group', async ($, on) => {
    groups(on)
    await $.turn.start({ turnId: 'turn-1', text: 'go' })
    await append($, 'm1', [use('a', 'Read', { file_path: 'a.ts' })])
    await append($, 'm2', [{ type: 'text', text: 'Now the tests.' }])
    await append($, 'm3', [use('b', 'Read', { file_path: 'b.ts' })])
    await $.turn.start({ turnId: 'turn-2', text: 'again' })
    await append($, 'm4', [use('c', 'Read', { file_path: 'c.ts' })])

    for (const id of ['a', 'b', 'c']) expect(await textOf(await row($, call(id, 'Read')))).toContain('Read 1 file')
  })

  test('a failed call shows under its folded group, and the line ends in ✗', async ($, on) => {
    groups(on)
    mock.clock(on)
    on('tool.call', (_, e) => (e.tool_use_id === 'b' ? { result: 'no such file', isError: true } : { result: {} }) as never)
    await $.turn.start({ turnId: 'turn-1', text: 'go' })
    await append($, 'm1', [use('a', 'Read', { file_path: 'a.ts' }), use('b', 'Read', { file_path: 'b.ts' })])
    await $.tool.call({ tool: 'Read', file_path: 'a.ts', tool_use_id: 'a' } as never)
    await $.tool.call({ tool: 'Read', file_path: 'b.ts', tool_use_id: 'b' } as never)

    expect(await textOf(await row($, call('a', 'Read', { file_path: 'a.ts' })))).toContain('Read 2 files ✗')
    expect(await textOf(await row($, call('b', 'Read', { file_path: 'b.ts' }, { isErrored: true, output: 'no such file' })))).toContain('✗ no such file')
  })

  test('the line names the call running now, then how long the group took', async ($, on) => {
    groups(on)
    const clock = mock.clock(on)
    let finish = () => {}
    on('tool.call', async () => {
      await clock.advance(2_000)
      await new Promise<void>(resolve => { finish = resolve })
      await clock.advance(1_500)
      return { result: {} } as never
    })
    await $.turn.start({ turnId: 'turn-1', text: 'go' })
    await append($, 'm1', [use('a', 'Bash', { command: 'npm test' })])
    const first = await row($, call('a', 'Bash', { command: 'npm test' }, { isRunning: true }))
    const running = $.tool.call({ tool: 'Bash', command: 'npm test', tool_use_id: 'a' } as never)
    await clock.advance(0)

    expect(await textOf(first)).toMatch(/Ran 1 command ⏳ \S+ Bash npm test/)
    finish()
    await running
    expect(await textOf(first)).toContain('Ran 1 command ✓ · 3.5s')
  })

  test('a folded group hides its diffs; ctrl+o draws every call in full', async ($, on) => {
    groups(on)
    await $.turn.start({ turnId: 'turn-1', text: 'go' })
    await append($, 'm1', [use('toolu_1', 'Edit', EDIT.input)])
    const result = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'ToolResult', requestId: 'toolu_1', props: EDIT as never })
    expect(await result.find({ type: 'Code' })).toBeUndefined()
    await result.unmount()

    const expanded = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'ToolResult', requestId: 'toolu_1', props: { ...EDIT, isExpanded: true } as never })
    expect(await expanded.find({ type: 'Code' })).toBeDefined()
    const flat = await textOf(await row($, { ...call('toolu_1', 'Edit', EDIT.input), isExpanded: true } as never))
    expect(flat).toContain('Edit D:\\Repo\\a.ts')
    expect(flat).not.toContain('Edited 1 file')
  })

  test("the engine's own fold draws its calls into the group", async ($, on) => {
    groups(on)
    await $.turn.start({ turnId: 'turn-1', text: 'go' })
    await append($, 'm1', [use('a', 'Read', { file_path: 'a.ts' }), use('b', 'Glob', { pattern: '*.ts' }), use('c', 'Bash', { command: 'ls' })])
    const props = { calls: [call('a', 'Read', { file_path: 'a.ts' }), call('b', 'Glob', { pattern: '*.ts' })], isActive: false, isExpanded: false, isCallsOnly: true }
    const fold = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'ToolGroup', props: props as never })
    expect(await textOf(fold)).toContain('Read 1 file, searched once and ran 1 command')
    expect(await textOf(fold)).not.toContain('*.ts')
    expect(await textOf(await row($, call('c', 'Bash', { command: 'ls' })))).toBe('')

    const unfolded = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'ToolGroup', props: { ...props, isExpanded: true } as never })
    expect(await unfolded.find({ key: 'engine' })).toBeDefined()
  })

  test('a session that starts on a transcript groups the calls already in it, once', async ($, on) => {
    groups(on)
    on('session.start', () => ({ cwd: 'D:\\Repo' }) as never)
    on('command.register', (_, e) => ({ value: { command: e.name } }) as never)
    const reminder = { type: 'text', text: '<system-reminder>x</system-reminder>' }
    on('session.messages', () => ({ value: [
      { role: 'user', content: [{ type: 'text', text: 'go' }] },
      { role: 'assistant', content: [use('a', 'Read', { file_path: 'a.ts' })] },
      { role: 'user', content: [{ type: 'tool_result', tool_use_id: 'a', content: 'ok' }, reminder] },
      { role: 'assistant', content: [use('b', 'Bash', { command: 'ls' })] },
      { role: 'user', content: [{ type: 'tool_result', tool_use_id: 'b', content: 'boom', is_error: true }] },
      { role: 'user', content: [{ type: 'text', text: 'again' }] },
      { role: 'assistant', content: [use('c', 'Read', { file_path: 'c.ts' })] },
    ] }) as never)

    await $.session.start({ cwd: 'D:\\Repo', surface: 'terminal' } as never)
    await $.session.start({ cwd: 'D:\\Repo', surface: 'terminal' } as never)

    expect(await textOf(await row($, call('a', 'Read')))).toContain('Read 1 file and ran 1 command ✗')
    expect(await textOf(await row($, call('b', 'Bash')))).toBe('')
    expect(await textOf(await row($, call('c', 'Read')))).toContain('Read 1 file ✓')
  })
})
