import { expect, test } from 'claude-code/testing'
import type { On } from 'claude-code'

const REPO = '/mnt/data/Git/aikit'
const WINDOWS = 'D:/PersonalGit/aikit'
const SKILL = 'plugins/engineering/skills/demo'
const ENGINE = { type: 'Box', props: {}, children: [] }
const ROWS = JSON.stringify({ skills: [
  { name: 'fine', source: 'example', mode: 'merge', paths: ['plugins/engineering/skills/fine'], commits: 0, files: [], sha: 'a', upstream_sha: 'a' },
  { name: 'demo', source: 'example', mode: 'merge', paths: [SKILL], commits: 2, files: ['SKILL.md'], sha: 'a', upstream_sha: 'b' },
] })
const PATCH = [
  'diff --git a/skills/demo/SKILL.md b/skills/demo/SKILL.md',
  '--- a/skills/demo/SKILL.md',
  '+++ b/skills/demo/SKILL.md',
  '@@ -1,4 +1,4 @@',
  ' ## Rules',
  ' ',
  '-Forcing ideas into groups of three.',
  '+Do not force ideas into groups of three.',
].join('\n')
const LONG_PATCH = PATCH + '\n' + Array.from({ length: 20 }, (_, i) => `+line ${i}`).join('\n')

type World = { diffFails?: boolean; mergeFails?: boolean; dirty?: boolean; patch?: string }

function setup(on: On, root = REPO, world: World = {}) {
  const calls: string[][] = []
  const spawned: { prompt: string; model?: string }[] = []
  let edited = false
  on('session.start', () => ({ cwd: root }) as never)
  on('session.root', () => ({ value: root }) as never)
  on('fs.read', (_, e) => {
    if (![REPO, WINDOWS].some(repo => e.path.replace(/\\/g, '/').endsWith(`${repo}/.claude-plugin/marketplace.json`))) throw new Error(`Missing file: ${e.path}`)
    return { value: JSON.stringify({ name: 'aikit' }) }
  })
  on('command.register', (_, e) => ({ value: { command: e.name } }) as never)
  on('ui.open', () => ({ value: { isPlaced: true } }) as never)
  on('ui.render', () => ENGINE as never)
  on('turn.start', (_, e) => ({ turnId: e.turnId }))
  on('turn.complete', (_, e) => ({ text: e.answer }) as never)
  on('model.complete', () => ({ value: { isAnswered: true, text: 'Upstream adds twenty example lines.', usage: {} } }) as never)
  on('agent.spawn', (_, e) => { spawned.push(e as never); edited = true; return { model: 'sonnet' } as never })
  on('process.run', (_, e) => {
    const argv = (e as { argv: string[] }).argv
    const ok = (stdout = '') => ({ value: { exitCode: 0, stdout, stderr: '' } }) as never
    calls.push(argv)
    if (argv[0] === 'git' && argv[1] === 'rev-parse') return ok(`${root}\n`)
    if (argv[0] === 'git' && argv[1] === 'status') return ok(world.dirty || edited ? ` M ${SKILL}/SKILL.md\n` : '')
    if (argv[0] === 'git' && argv[1] === 'diff') return ok(PATCH)
    if (argv[0] === 'git' && (argv[1] === 'checkout' || argv[1] === 'clean')) { edited = false; return ok() }
    if (argv.includes('merge') && world.mergeFails) return { value: { exitCode: 1, stdout: 'CONFLICTS: 1', stderr: 'merge incomplete' } } as never
    if (argv.includes('diff') && world.diffFails) return { value: { exitCode: 1, stdout: '', stderr: 'no cache' } } as never
    return ok(argv.includes('status') ? ROWS : argv.includes('diff') ? world.patch ?? PATCH : 'ok')
  })
  return { calls, spawned }
}

async function open($: any, root = REPO) {
  await $.session.start({ cwd: root, surface: 'terminal' } as never)
  await $.command.run({ command: 'vendor' } as never)
  return $.ui.mount({ plugin: 'vendor-workbench', surface: 'terminal', component: 'Pane', requestId: 'vendor-workbench', props: { title: 'Vendor skills' } as never })
}
const texts = async (ui: any) => (await ui.findAll({ type: 'Text' })).map((t: { text: string }) => t.text).join('\n')
const begin = ($: any, prompt: string, agentId = 'porter') => $.turn.start({ turnId: 't', agentId, text: prompt } as never)
const answer = ($: any, text: string) => $.turn.complete({ turnId: 't', agentId: 'porter', answer: text, durationMs: 1, isAborted: false, reason: 'answer' } as never)
const ran = (calls: string[][], word: string) => calls.some(argv => argv[0] !== 'git' && argv.includes(word))

test('startup does not fetch upstream', async ($, on) => {
  setup(on)
  await $.session.start({ cwd: REPO, surface: 'terminal' } as never)
  const ui = await $.ui.mount({ plugin: 'vendor-workbench', surface: 'terminal', component: 'Pane', requestId: 'vendor-workbench', props: { title: 'Vendor skills' } as never })
  expect(await texts(ui)).not.toContain('demo')
})

test('/vendor refuses another repository', async ($, on) => {
  setup(on, '/tmp/elsewhere')
  await $.session.start({ cwd: '/tmp/elsewhere', surface: 'terminal' } as never)
  const result = await $.command.run({ command: 'vendor' } as never)
  expect(result.text).toContain('only inside')
})

test('/vendor opens in a Windows checkout with python', async ($, on) => {
  const { calls } = setup(on, WINDOWS)
  await open($, WINDOWS)
  expect(calls.some(argv => argv[0] === 'python' && argv[1] === `${WINDOWS}/scripts/vendor-sync.py`)).toBe(true)
})

test('selecting shows the drifted skill as word edits under their section, with only Port to press', async ($, on) => {
  const { calls } = setup(on)
  const ui = await open($)
  expect(calls.some(argv => argv.includes('fetch'))).toBe(false)
  const shown = await texts(ui)
  expect(shown).toContain('§ Rules')
  expect(shown).toContain('Forcing')
  expect(shown).not.toContain('@@')
  const buttons = (await ui.findAll({ type: 'Button' })).map((b: { key: string }) => b.key).filter((k: string) => !k.startsWith('skill-'))
  expect(buttons.sort()).toEqual(['check', 'close-vendor', 'port'])
})

test('a long diff gets a summary above it', async ($, on) => {
  setup(on, REPO, { patch: LONG_PATCH })
  const ui = await open($)
  expect(await texts(ui)).toContain('Upstream adds twenty example lines.')
})

test('a short diff gets no summary', async ($, on) => {
  setup(on)
  const ui = await open($)
  expect(await texts(ui)).not.toContain('Upstream adds')
})

test('Port stays available when the diff cannot be shown', async ($, on) => {
  setup(on, REPO, { diffFails: true })
  const ui = await open($)
  expect(await ui.find({ key: 'port' })).toBeDefined()
})

test('Check for updates is explicit and reloads the diff', async ($, on) => {
  const { calls } = setup(on)
  const ui = await open($)
  await ui.press({ key: 'check' })
  expect(calls.some(argv => argv.includes('fetch'))).toBe(true)
  expect(await ui.find({ key: 'port' })).toBeDefined()
})

test('Port merges cleanly without Claude', async ($, on) => {
  const { calls, spawned } = setup(on)
  const ui = await open($)
  await ui.press({ key: 'port' })
  expect(ran(calls, 'merge')).toBe(true)
  expect(spawned.length).toBe(0)
  expect(await texts(ui)).toContain('Merged cleanly')
})

test('Port refuses a skill with uncommitted changes', async ($, on) => {
  const { calls, spawned } = setup(on, REPO, { dirty: true })
  const ui = await open($)
  await ui.press({ key: 'port' })
  expect(ran(calls, 'merge')).toBe(false)
  expect(spawned.length).toBe(0)
  expect(await texts(ui)).toContain('Commit or discard')
})

test('a conflict is reverted and handed to Sonnet, whose port is recorded', async ($, on) => {
  const { calls, spawned } = setup(on, REPO, { mergeFails: true })
  const ui = await open($)
  await ui.press({ key: 'port' })
  await begin($, spawned[0]!.prompt)
  expect(calls.some(argv => argv[0] === 'git' && argv[1] === 'checkout')).toBe(true)
  expect(spawned[0]?.model).toBe('sonnet')
  expect(spawned[0]?.prompt).toContain('Do not force ideas into groups of three.')
  expect(await texts(ui)).toContain('Claude is adapting demo')
  await answer($, 'PORTED\nAdded the rule to our Rules section.')
  expect(ran(calls, 'ported')).toBe(true)
  const shown = await texts(ui)
  expect(shown).toContain('Added the rule to our Rules section.')
  expect(shown).toContain('§ Rules')
})

test('NOTHING reverts any edits and marks the update reviewed', async ($, on) => {
  const { calls, spawned } = setup(on, REPO, { mergeFails: true })
  const ui = await open($)
  await ui.press({ key: 'port' })
  await begin($, spawned[0]!.prompt)
  await answer($, 'NOTHING\nOur Parent section already covers it.')
  expect(ran(calls, 'skip')).toBe(true)
  expect(ran(calls, 'ported')).toBe(false)
  expect(await texts(ui)).toContain('Our Parent section already covers it.')
})

test('a failed port is reverted and leaves the SHA alone', async ($, on) => {
  const { calls, spawned } = setup(on, REPO, { mergeFails: true })
  const ui = await open($)
  await ui.press({ key: 'port' })
  await begin($, spawned[0]!.prompt)
  await answer($, 'FAILED\nThe file was unreadable.')
  expect(ran(calls, 'skip') || ran(calls, 'ported')).toBe(false)
  expect(await texts(ui)).toContain('Port failed; demo is unchanged.')
  expect(await ui.find({ key: 'port' })).toBeDefined()
})

test('another agent does not touch the port', async ($, on) => {
  const { calls, spawned } = setup(on, REPO, { mergeFails: true })
  const ui = await open($)
  await ui.press({ key: 'port' })
  await begin($, 'Read README.md.', 'someone-else')
  await begin($, spawned[0]!.prompt)
  await $.turn.complete({ turnId: 't', agentId: 'someone-else', answer: 'PORTED', durationMs: 1, isAborted: false, reason: 'answer' } as never)
  expect(ran(calls, 'ported')).toBe(false)
  expect(await texts(ui)).toContain('Claude is adapting demo')
})
