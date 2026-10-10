import { expect, test } from 'claude-code/testing'
import type { On } from 'claude-code'

const REPO = '/mnt/data/Git/aikit'
const ENGINE = { type: 'Box', props: {}, children: [] }
const ROWS = JSON.stringify({ skills: [{ name: 'demo', source: 'example', mode: 'merge', commits: 2, files: ['SKILL.md'], sha: 'a', upstream_sha: 'b' }] })

function setup(on: On, root = REPO) {
  on('session.start', () => ({ cwd: root }) as never)
  on('session.root', () => ({ value: root }) as never)
  on('command.register', (_, e) => ({ value: { command: e.name } }) as never)
  on('ui.open', () => ({ value: { isPlaced: true } }) as never)
  on('ui.render', () => ENGINE as never)
  on('process.run', (_, e) => {
    const argv = (e as { argv: string[] }).argv
    if (argv[0] === 'git') return { value: { exitCode: 0, stdout: `${REPO}\n`, stderr: '' } } as never
    return { value: { exitCode: 0, stdout: argv.includes('status') ? ROWS : argv.includes('diff') ? 'patch' : 'ok', stderr: '' } } as never
  })
}

test('startup does not fetch upstream', async ($, on) => {
  setup(on)
  await $.session.start({ cwd: REPO, surface: 'terminal' } as never)
  const ui = await $.ui.mount({ plugin: 'vendor-workbench', surface: 'terminal', component: 'Pane', requestId: 'vendor-workbench', props: { title: 'Vendor skills' } as never })
  expect((await ui.findAll({ type: 'Text' })).map(t => t.text).join('')).not.toContain('demo')
})

test('/vendor refuses another repository', async ($, on) => {
  setup(on, '/tmp/elsewhere')
  await $.session.start({ cwd: '/tmp/elsewhere', surface: 'terminal' } as never)
  const result = await $.command.run({ command: 'vendor' } as never)
  expect(result.text).toContain('only inside')
})

test('/vendor opens a pane with cached status', async ($, on) => {
  setup(on)
  await $.session.start({ cwd: REPO, surface: 'terminal' } as never)
  await $.command.run({ command: 'vendor' } as never)
  const ui = await $.ui.mount({ plugin: 'vendor-workbench', surface: 'terminal', component: 'Pane', requestId: 'vendor-workbench', props: { title: 'Vendor skills' } as never })
  expect((await ui.findAll({ type: 'Button' })).some(b => b.text.includes('demo'))).toBe(true)
  expect(await ui.find({ key: 'merge' })).toBeUndefined()
  await ui.press({ key: 'diff' })
  expect(await ui.find({ key: 'merge' })).toBeDefined()
})


test('Check is explicit; a diff must be viewed before Merge', async ($, on) => {
  setup(on)
  await $.session.start({ cwd: REPO, surface: 'terminal' } as never)
  await $.command.run({ command: 'vendor' } as never)
  const ui = await $.ui.mount({ plugin: 'vendor-workbench', surface: 'terminal', component: 'Pane', requestId: 'vendor-workbench', props: { title: 'Vendor skills' } as never })
  expect(await ui.find({ key: 'merge' })).toBeUndefined()
  await ui.press({ key: 'diff' })
  expect(await ui.find({ key: 'merge' })).toBeDefined()
  await ui.press({ key: 'check' })
  expect(await ui.find({ key: 'merge' })).toBeUndefined()
})
