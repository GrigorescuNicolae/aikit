import { expect, test } from 'claude-code/testing'
import type { On } from 'claude-code'

const REPO = '/mnt/data/Git/aikit'
const WINDOWS = 'D:/PersonalGit/aikit'
const ENGINE = { type: 'Box', props: {}, children: [] }
const ROWS = JSON.stringify({ skills: [
  { name: 'fine', source: 'example', mode: 'merge', commits: 0, files: [], sha: 'a', upstream_sha: 'a' },
  { name: 'demo', source: 'example', mode: 'merge', commits: 2, files: ['SKILL.md'], sha: 'a', upstream_sha: 'b' },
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

function setup(on: On, root = REPO, opts: { diffFails?: boolean } = {}) {
  const calls: string[][] = []
  on('session.start', () => ({ cwd: root }) as never)
  on('session.root', () => ({ value: root }) as never)
  on('fs.read', (_, e) => {
    if (![REPO, WINDOWS].some(repo => e.path.replace(/\\/g, '/').endsWith(`${repo}/.claude-plugin/marketplace.json`))) throw new Error(`Missing file: ${e.path}`)
    return { value: JSON.stringify({ name: 'aikit' }) }
  })
  on('command.register', (_, e) => ({ value: { command: e.name } }) as never)
  on('ui.open', () => ({ value: { isPlaced: true } }) as never)
  on('ui.render', () => ENGINE as never)
  on('process.run', (_, e) => {
    const argv = (e as { argv: string[] }).argv
    calls.push(argv)
    if (argv[0] === 'git') return { value: { exitCode: 0, stdout: `${root}\n`, stderr: '' } } as never
    if (argv.includes('diff') && opts.diffFails) return { value: { exitCode: 1, stdout: '', stderr: 'no cache' } } as never
    return { value: { exitCode: 0, stdout: argv.includes('status') ? ROWS : argv.includes('diff') ? PATCH : 'ok', stderr: '' } } as never
  })
  return calls
}

async function open($: any) {
  await $.session.start({ cwd: REPO, surface: 'terminal' } as never)
  await $.command.run({ command: 'vendor' } as never)
  return $.ui.mount({ plugin: 'vendor-workbench', surface: 'terminal', component: 'Pane', requestId: 'vendor-workbench', props: { title: 'Vendor skills' } as never })
}
const texts = async (ui: any) => (await ui.findAll({ type: 'Text' })).map((t: { text: string }) => t.text).join('\n')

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
  const calls = setup(on, WINDOWS)
  await $.session.start({ cwd: WINDOWS, surface: 'terminal' } as never)
  const result = await $.command.run({ command: 'vendor' } as never)
  expect(result.text).toContain('opened')
  expect(calls.some(argv => argv[0] === 'python' && argv[1] === `${WINDOWS}/scripts/vendor-sync.py`)).toBe(true)
})

test('/vendor selects the drifted skill and shows its changes before Apply', async ($, on) => {
  const calls = setup(on)
  const ui = await open($)
  expect(calls.some(argv => argv.includes('fetch'))).toBe(false)
  expect(calls.some(argv => argv.includes('diff') && argv.includes('demo'))).toBe(true)
  const buttons = (await ui.findAll({ type: 'Button' })).map((b: { text: string }) => b.text)
  expect(buttons.findIndex((t: string) => t.includes('demo'))).toBeLessThan(buttons.findIndex((t: string) => t.includes('fine')))
  expect(await ui.find({ key: 'merge' })).toBeDefined()
})

test('Apply and Mark as reviewed stay available without a full diff', async ($, on) => {
  setup(on, REPO, { diffFails: true })
  const ui = await open($)
  expect(await ui.find({ key: 'merge' })).toBeDefined()
  expect(await ui.find({ key: 'skip' })).toBeDefined()
})

test('Check for updates is explicit and reloads the diff', async ($, on) => {
  const calls = setup(on)
  const ui = await open($)
  await ui.press({ key: 'check' })
  expect(calls.some(argv => argv.includes('fetch'))).toBe(true)
  expect(await ui.find({ key: 'merge' })).toBeDefined()
})

test('changes read as word edits under their section, raw diff on demand', async ($, on) => {
  setup(on)
  const ui = await open($)
  const readable = await texts(ui)
  expect(readable).toContain('§ Rules')
  expect(readable).toContain('Forcing')
  expect(readable).not.toContain('@@')
  await ui.press({ key: 'raw' })
  expect(await texts(ui)).toContain('@@ -1,4 +1,4 @@')
})
