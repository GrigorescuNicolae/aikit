import { expect, mock, test } from 'claude-code/testing'
import type { TestBody } from 'claude-code/testing'
import type { On } from 'claude-code'
import { commandLineArgs, normalizeMcpMode, selectedProfiles, MCP_MODES } from '../hooks/mcp'

const SESSION = '22222222-2222-4222-8222-222222222222'
const MODEL = 'claude-opus-5-5'
const DIR = '/home/me/.claude/mcp-profiles'
const CLAUDE_JSON = '/home/me/.claude.json'
const CONFIG = JSON.stringify({ mcpServers: { server: { command: 'server' } } })
const CLEAN = ['env', ...['CLAUDECODE', 'CLAUDE_CODE_ENTRYPOINT', 'CLAUDE_CODE_SESSION_ID', 'CLAUDE_CODE_CHILD_SESSION', 'CLAUDE_CODE_SESSION_ATTENDED', 'CLAUDE_PID', 'CLAUDE_CODE_MESSAGING_SOCKET', 'CLAUDE_CODE_MESSAGING_TOKEN', 'CLAUDE_CODE_EXECPATH', 'CLAUDE_EFFORT'].flatMap(name => ['-u', name])]
const ENGINE = { type: 'Box', props: {}, children: [] }
/* the host resolves a POSIX path against the drive on Windows (D:\home\me\...); the fixture keys stay POSIX */
const posix = (path: string) => path.replace(/^[A-Za-z]:/, '').replace(/\\/g, '/')

function world(on: On, launch: string[] = ['claude', '--mcp-config', `${DIR}/one.json`]) {
  const files: Record<string, string> = { [`${DIR}/one.json`]: CONFIG, [`${DIR}/two.json`]: CONFIG, [`${DIR}/bad.json`]: '{' }
  const env: Record<string, string> = { HOME: '/home/me' }
  const state: { terminals: string[]; launchError?: string; sessionId?: string; held?: Promise<void>; entered?: () => void; plugins?: string } = { terminals: ['konsole'] }
  const opened: string[][] = []
  const claude: { argv: string[]; cwd?: string }[] = []
  mock.store(on)
  on('env.get', (_, e) => ({ value: env[e.name] }))
  on('process.run', async (_, e) => {
    const ok = (stdout = '') => ({ value: { exitCode: 0, stdout, stderr: '', isStdoutTruncated: false, isStderrTruncated: false } })
    const fail = (stderr = '') => ({ value: { exitCode: 1, stdout: '', stderr, isStdoutTruncated: false, isStderrTruncated: false } })
    if (e.argv[2]?.includes('cmdline')) return ok(launch.join('\0') + '\0')
    if (e.argv[3]?.endsWith('.CommandLine')) return ok(`${launch.map(arg => arg.includes(' ') ? `"${arg}"` : arg).join(' ')}\r\n`)
    if (e.argv[2]?.includes('command -v')) return state.terminals.includes(e.argv[4]!) ? ok() : fail()
    if (e.argv[2] === 'echo $PPID' || e.argv[3]?.endsWith('.ParentProcessId')) return ok('4242\n')
    if (e.argv[0] === 'claude') {
      claude.push({ argv: [...e.argv], cwd: e.init?.cwd })
      if (e.argv[1] === 'plugin' && e.argv[2] === 'list') return ok(state.plugins ?? JSON.stringify([{ id: 'a@m', scope: 'user' }, { id: 'b@m', scope: 'user' }]))
      if (e.argv[1] === 'plugin' && e.argv[2] === 'update') return ok(e.argv[4] === 'a@m' ? JSON.stringify({ updateOutcome: 'updated', oldVersion: '1.0.0', newVersion: '1.1.0' }) : JSON.stringify({ outcome: 'ok' }))
      if (e.argv[1] === 'mcp' && e.argv[2] === 'remove') {
        const data = JSON.parse(files[CLAUDE_JSON]!)
        if (e.argv[5] === 'user') delete data.mcpServers[e.argv[3]!]
        else delete data.projects[e.init!.cwd!].mcpServers[e.argv[3]!]
        files[CLAUDE_JSON] = JSON.stringify(data)
      }
      if (e.argv[1] === 'mcp' && e.argv[2] === 'add-json') {
        const data = JSON.parse(files[CLAUDE_JSON] ?? '{}')
        if (data.mcpServers?.[e.argv[3]!]) return fail(`MCP server ${e.argv[3]} already exists in user config`)
        data.mcpServers = { ...data.mcpServers, [e.argv[3]!]: JSON.parse(e.argv[4]!) }
        files[CLAUDE_JSON] = JSON.stringify(data)
      }
      return ok()
    }
    if (e.argv[0] === 'rm') {
      delete files[posix(e.argv[3]!)]
      return ok()
    }
    state.entered?.()
    await state.held
    opened.push([...e.argv])
    return state.launchError ? fail(state.launchError) : ok(e.argv[0] === 'orca' ? JSON.stringify({ ok: true, result: { terminal: { handle: 'term_new' } } }) : '')
  })
  on('fs.read', (_, e) => {
    if (!(posix(e.path) in files)) throw new Error(`Missing file: ${e.path}`)
    return { value: files[posix(e.path)]! }
  })
  on('fs.write', ((_: unknown, e: { path: string; text: string }) => { files[posix(e.path)] = e.text; return { value: undefined } }) as never)
  on('fs.exists', (_, e) => ({ value: posix(e.path) === DIR || posix(e.path) in files }))
  on('fs.list', () => ({ value: Object.keys(files).filter(path => path.startsWith(`${DIR}/`)).map(path => ({ name: path.slice(DIR.length + 1), kind: 'file', size: 10, mtimeMs: 0, isLink: false })) }))
  on('session.id', () => ({ value: state.sessionId ?? SESSION }))
  on('session.cwd', () => ({ value: '/repo' }))
  on('session.model', () => ({ value: MODEL }))
  on('ui.render', () => ENGINE as never)
  return { files, env, state, opened, claude }
}

async function openToolbox($: Parameters<TestBody>[0]) {
  const footer = await $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'SessionMode', props: { modes: [] } as never })
  await footer.press({ key: 'open-toolbox' })
  return $.ui.mount({ plugin: 'toolbox', surface: 'terminal', component: 'AbovePrompt', props: { hasSurvey: false } as never })
}

async function openPanel($: Parameters<TestBody>[0]) {
  const panel = await openToolbox($)
  await panel.press({ key: 'tab-mcp' })
  return panel
}

const text = async (panel: Awaited<ReturnType<typeof openPanel>>) => (await panel.findAll({ type: 'Text' })).map(node => node.text).join('')

test('profiles sort by name and invalid JSON is marked and cannot be picked', async ($, on) => {
  world(on)
  const panel = await openPanel($)
  expect((await panel.findAll({ type: 'Text' })).map(node => node.text).filter(label => label.includes('☐') || label.includes('☑'))).toEqual(['1: ☐ bad ⚠'])
  expect(await text(panel)).toContain('Profiles 1/3')
  expect((await panel.find({ key: 'mcp-profile-bad' }))?.type).toBe('Box')
  expect((await panel.find({ key: 'mcp-profile-two' }))?.type).toBe('Button')
})

test('profiles live under CLAUDE_CONFIG_DIR when it is set', async ($, on) => {
  const { env } = world(on, ['claude'])
  env.CLAUDE_CONFIG_DIR = '/elsewhere/claude'
  const panel = await openPanel($)
  expect(await text(panel)).toContain('Add /elsewhere/claude/mcp-profiles/<name>.json')
})

test('launch profiles are the --mcp-config files inside the profiles folder', () => {
  expect(selectedProfiles(['claude', '--mcp-config', `${DIR}/one.json`, `${DIR}/Two.JSON`, '/elsewhere/x.json', '--model', 'm', `--mcp-config=${DIR}/three.json`], DIR)).toEqual(['one', 'Two', 'three'])
  expect(selectedProfiles(['claude', '--mcp-config', 'C:\\Users\\me\\.claude\\mcp-profiles\\one.json'], 'C:/Users/me/.claude/mcp-profiles')).toEqual(['one'])
})

test('permission modes are Auto and Skip permissions, with old modes migrating to Auto', () => {
  expect(MCP_MODES.map(mode => mode.value)).toEqual(['auto', 'bypassPermissions'])
  for (const mode of ['default', 'acceptEdits', 'plan', 'dontAsk', undefined]) expect(normalizeMcpMode(mode)).toBe('auto')
  expect(normalizeMcpMode('bypassPermissions')).toBe('bypassPermissions')
})

test('the panel preselects launch profiles and cancel restores them', async ($, on) => {
  world(on)
  const panel = await openPanel($)
  expect((await panel.find({ key: 'mcp-profile-one' }))?.text).toContain('☑')
  expect((await panel.find({ key: 'mcp-mode' }))?.text).toBe('Auto')
  await panel.press({ key: 'mcp-mode' })
  expect((await panel.find({ key: 'mcp-mode' }))?.text).toBe('Skip permissions')
  await panel.press({ key: 'mcp-profile-two' })
  await panel.press({ key: 'mcp-cancel' })
  expect((await panel.find({ key: 'mcp-profile-two' }))?.text).toContain('☐')
  expect((await panel.find({ key: 'mcp-mode' }))?.text).toBe('Auto')
})

test('outside Orca the button forks this session into a new terminal running claude directly', async ($, on) => {
  const { opened } = world(on)
  const panel = await openPanel($)
  expect((await panel.find({ key: 'mcp-apply' }))?.text).toBe('Open new')
  await panel.press({ key: 'mcp-profile-two' })
  await panel.press({ key: 'mcp-mode' })
  await panel.press({ key: 'mcp-apply' })
  expect(opened).toEqual([['sh', '-c', 'setsid -f "$@" >/dev/null 2>&1 </dev/null', 'sh', 'konsole', '-e', ...CLEAN, 'claude',
    '--mcp-config', `${DIR}/one.json`, `${DIR}/two.json`, '--resume', SESSION, '--fork-session', '--model', MODEL, '--dangerously-skip-permissions']])
  expect(await text(panel)).toContain('this one stays open.')
})

test('no profiles opens without --mcp-config, in auto mode', async ($, on) => {
  const { opened } = world(on)
  const panel = await openPanel($)
  await panel.press({ key: 'mcp-profile-one' })
  await panel.press({ key: 'mcp-apply' })
  expect(opened[0]!.slice(7 + CLEAN.length)).toEqual(['--resume', SESSION, '--fork-session', '--model', MODEL, '--permission-mode', 'auto'])
})

test('inside Orca, restart resumes the same session in a new tab once this Claude exits, then closes this tab', async ($, on) => {
  const { env, opened } = world(on)
  env.ORCA_TERMINAL_HANDLE = 'term_self'
  const panel = await openPanel($)
  expect((await panel.find({ key: 'mcp-apply' }))?.text).toBe('Restart')
  await panel.press({ key: 'mcp-profile-two' })
  await panel.press({ key: 'mcp-apply' })
  const wait = `'while kill -0 "$1" 2>/dev/null; do sleep 0.2; done; shift; exec claude "$@"'`
  expect(opened).toEqual([
    ['orca', 'terminal', 'create', '--worktree', 'current', '--json', '--title', 'claude: one, two', '--command',
      `'sh' '-c' ${wait} 'sh' '4242' '--mcp-config' '${DIR}/one.json' '${DIR}/two.json' '--resume' '${SESSION}' '--model' '${MODEL}' '--permission-mode' 'auto'`],
    ['orca', 'terminal', 'switch', '--terminal', 'term_new'],
    ['orca', 'terminal', 'close', '--terminal', 'term_self'],
  ])
})

test('an Orca refusal shows its reason and keeps this tab', async ($, on) => {
  const { env, state, opened } = world(on)
  env.ORCA_TERMINAL_HANDLE = 'term_self'
  state.launchError = 'Orca runtime is not reachable'
  const panel = await openPanel($)
  await panel.press({ key: 'mcp-apply' })
  expect(await text(panel)).toContain('Orca runtime is not reachable')
  expect(opened.some(argv => argv.includes('close'))).toBe(false)
})

test('$TERMINAL wins over the built-in list', async ($, on) => {
  const { env, state, opened } = world(on)
  env.TERMINAL = 'kitty'
  state.terminals = ['kitty', 'konsole']
  const panel = await openPanel($)
  await panel.press({ key: 'mcp-apply' })
  expect(opened[0]!.slice(4, 6)).toEqual(['kitty', 'env'])
})

test('Windows forks into a new PowerShell window without the variables that mark a child of this Claude', async ($, on) => {
  const { env, opened } = world(on)
  env.OS = 'Windows_NT'
  const panel = await openPanel($)
  expect((await panel.find({ key: 'mcp-apply' }))?.text).toBe('Open new')
  await panel.press({ key: 'mcp-apply' })
  expect(opened[0]!.slice(0, 3)).toEqual(['powershell', '-NoProfile', '-Command'])
  expect(opened[0]![3]).toContain('Remove-Item Env:CLAUDECODE,Env:CLAUDE_CODE_ENTRYPOINT,')
  expect(opened[0]![3]).toContain(`Start-Process claude -ArgumentList '"--mcp-config" "${DIR}/one.json" "--resume" "${SESSION}" "--fork-session" "--model" "${MODEL}" "--permission-mode" "auto"'`)
})

test('Windows inside Orca restarts in a PowerShell tab that waits for this Claude, then closes this tab', async ($, on) => {
  const { env, opened } = world(on)
  env.OS = 'Windows_NT'
  env.ORCA_TERMINAL_HANDLE = 'term_self'
  const panel = await openPanel($)
  expect((await panel.find({ key: 'mcp-apply' }))?.text).toBe('Restart')
  await panel.press({ key: 'mcp-apply' })
  expect(opened).toEqual([
    ['orca', 'terminal', 'create', '--worktree', 'current', '--json', '--title', 'claude: one', '--shell', 'powershell.exe', '--command',
      `Wait-Process -Id 4242 -ErrorAction Ignore; & claude '--mcp-config' '${DIR}/one.json' '--resume' '${SESSION}' '--model' '${MODEL}' '--permission-mode' 'auto'`],
    ['orca', 'terminal', 'switch', '--terminal', 'term_new'],
    ['orca', 'terminal', 'close', '--terminal', 'term_self'],
  ])
})

test('Windows preselects the profiles in the command line this Claude was started with', async ($, on) => {
  const { env } = world(on, ['C:\\Program Files\\claude.exe', '--mcp-config', `${DIR}/two.json`])
  env.OS = 'Windows_NT'
  const panel = await openPanel($)
  expect((await panel.find({ key: 'mcp-profile-two' }))?.text).toContain('☑')
  expect((await panel.find({ key: 'mcp-profile-one' }))?.text).toContain('☐')
})

test('a Windows command line splits on whitespace outside double quotes', () => {
  expect(commandLineArgs('"C:\\Program Files\\claude.exe" --mcp-config "C:\\a b\\one.json" C:\\x\\two.json')).toEqual(['C:\\Program Files\\claude.exe', '--mcp-config', 'C:\\a b\\one.json', 'C:\\x\\two.json'])
})

test('busy main turns block opening; subagent turns do not', async ($, on) => {
  const { opened } = world(on)
  on('turn.start', (_, e) => ({ turnId: e.turnId }))
  on('turn.complete', (_, e) => ({ text: e.answer }))
  const panel = await openPanel($)
  await $.turn.start({ turnId: 'main', text: 'hello' })
  await $.turn.start({ turnId: 'child', text: 'child', agentId: 'agent' } as never)
  expect((await panel.find({ key: 'mcp-apply' }))?.type).toBe('Box')
  await $.turn.complete({ turnId: 'main', answer: 'done', durationMs: 1, reason: 'answer', isAborted: false })
  expect((await panel.find({ key: 'mcp-apply' }))?.type).toBe('Button')
  expect(opened).toEqual([])
})

test('concurrent clicks open one instance', async ($, on) => {
  const { state, opened } = world(on)
  let release!: () => void
  state.held = new Promise<void>(resolve => { release = resolve })
  const started = new Promise<void>(resolve => { state.entered = resolve })
  const panel = await openPanel($)
  const first = panel.press({ key: 'mcp-apply' })
  const second = panel.press({ key: 'mcp-apply' })
  await started
  for (const key of ['mcp-apply', 'mcp-mode', 'mcp-cancel', 'mcp-profile-two', 'tab-view', 'tab-plugins']) expect((await panel.find({ key }))?.type).toBe('Box')
  release()
  await Promise.all([first, second])
  expect(opened.length).toBe(1)
})

for (const failure of ['launch', 'no-terminal', 'session-id'] as const) {
  test(`failure ${failure} shows its reason and allows retry`, async ($, on) => {
    const { state, opened } = world(on)
    const panel = await openPanel($)
    if (failure === 'launch') state.launchError = 'konsole: cannot open display'
    if (failure === 'no-terminal') state.terminals = []
    if (failure === 'session-id') state.sessionId = 'invalid'
    await panel.press({ key: 'mcp-apply' })
    expect(await text(panel)).toContain({ launch: 'cannot open display', 'no-terminal': 'No terminal found', 'session-id': 'no resumable ID' }[failure])
    expect(await text(panel)).not.toContain('this one stays open.')
    delete state.launchError
    delete state.sessionId
    state.terminals = ['konsole']
    await panel.press({ key: 'mcp-apply' })
    expect(await text(panel)).toContain('this one stays open.')
    expect(opened.at(-1)).toContain(SESSION)
  })
}

test('an auto-starting server becomes a profile and stops starting by itself', async ($, on) => {
  const { files, claude } = world(on)
  const drawio = { type: 'stdio', command: 'npx', args: ['-y', '@drawio/mcp'], env: { TOKEN: 'secret' } }
  files[CLAUDE_JSON] = JSON.stringify({ mcpServers: { drawio }, projects: { '/repo': { mcpServers: { local: { command: 'x' } } }, '/other': {} } })
  const panel = await openPanel($)
  expect((await panel.find({ key: 'mcp-import-0' }))?.text).toBe('↧ drawio')
  expect((await panel.find({ key: 'mcp-import-1' }))?.text).toBe('↧ local (repo)')
  await panel.press({ key: 'mcp-import-0' })
  expect(JSON.parse(files[`${DIR}/drawio.json`]!)).toEqual({ mcpServers: { drawio } })
  expect(claude).toEqual([{ argv: ['claude', 'mcp', 'remove', 'drawio', '-s', 'user'], cwd: undefined }])
  expect((await panel.find({ key: 'mcp-import-0' }))?.text).toBe('↧ local (repo)')
  expect((await panel.find({ key: 'mcp-profile-drawio' }))?.type).toBe('Button')
  expect(await text(panel)).toContain('drawio is now a profile')
  await panel.press({ key: 'mcp-import-0' })
  expect(claude.at(-1)).toEqual({ argv: ['claude', 'mcp', 'remove', 'local', '-s', 'local'], cwd: '/repo' })
  expect(files[`${DIR}/local.json`]).toBeDefined()
})

test('importing never overwrites a different profile of the same name', async ($, on) => {
  const { files, claude } = world(on)
  files[CLAUDE_JSON] = JSON.stringify({ mcpServers: { one: { command: 'new' } } })
  const panel = await openPanel($)
  await panel.press({ key: 'mcp-import-0' })
  expect(await text(panel)).toContain('Profile one already exists with another config.')
  expect(files[`${DIR}/one.json`]).toBe(CONFIG)
  expect(claude).toEqual([])
})

test('importing a server that is already the same profile only stops it starting by itself', async ($, on) => {
  const { files, claude } = world(on)
  files[CLAUDE_JSON] = JSON.stringify({ mcpServers: { server: { type: 'stdio', env: {}, command: 'server' } } })
  files[`${DIR}/server.json`] = CONFIG
  const panel = await openPanel($)
  await panel.press({ key: 'mcp-import-0' })
  expect(files[`${DIR}/server.json`]).toBe(CONFIG)
  expect(claude).toEqual([{ argv: ['claude', 'mcp', 'remove', 'server', '-s', 'user'], cwd: undefined }])
  expect(await panel.find({ key: 'mcp-import-0' })).toBeUndefined()
})

test('a profile starts by itself again and its file is deleted', async ($, on) => {
  const { files, claude } = world(on)
  const codegraph = { type: 'stdio', command: 'codegraph', args: ['serve', '--mcp'], alwaysLoad: true }
  files[`${DIR}/codegraph.json`] = JSON.stringify({ mcpServers: { codegraph } })
  files[CLAUDE_JSON] = JSON.stringify({ mcpServers: {} })
  const panel = await openPanel($)
  expect(await panel.find({ key: 'mcp-restore-0' })).toBeUndefined()
  await panel.press({ key: 'mcp-restore-toggle' })
  expect((await panel.find({ key: 'mcp-restore-0' }))?.text).toBe('↥ codegraph')
  await panel.press({ key: 'mcp-restore-0' })
  expect(claude).toEqual([{ argv: ['claude', 'mcp', 'add-json', 'codegraph', JSON.stringify(codegraph), '-s', 'user'], cwd: undefined }])
  expect(JSON.parse(files[CLAUDE_JSON]!).mcpServers).toEqual({ codegraph })
  expect(files[`${DIR}/codegraph.json`]).toBeUndefined()
  expect(await panel.find({ key: 'mcp-profile-codegraph' })).toBeUndefined()
  expect((await panel.find({ key: 'mcp-import-0' }))?.text).toBe('↧ codegraph')
  expect(await text(panel)).toContain('codegraph starts by itself again')
})

test('restoring never overwrites a different always-on server of the same name', async ($, on) => {
  const { files, claude } = world(on)
  files[CLAUDE_JSON] = JSON.stringify({ mcpServers: { server: { command: 'other' } } })
  const panel = await openPanel($)
  await panel.press({ key: 'mcp-restore-toggle' })
  await panel.press({ key: 'mcp-restore-0' })
  expect(await text(panel)).toContain('server already starts by itself with another config.')
  expect(files[`${DIR}/one.json`]).toBe(CONFIG)
  expect(claude).toEqual([])
})

test('restoring a profile that already starts by itself only deletes the profile', async ($, on) => {
  const { files, claude } = world(on)
  files[CLAUDE_JSON] = JSON.stringify({ mcpServers: { server: { type: 'stdio', command: 'server' } } })
  const panel = await openPanel($)
  await panel.press({ key: 'mcp-restore-toggle' })
  await panel.press({ key: 'mcp-restore-0' })
  expect(claude).toEqual([])
  expect(files[`${DIR}/one.json`]).toBeUndefined()
})

test('update plugins refreshes the marketplaces, updates each plugin and reports what moved', async ($, on) => {
  const { claude } = world(on)
  const panel = await openToolbox($)
  await panel.press({ key: 'tab-plugins' })
  await panel.press({ key: 'plugins-update' })
  expect(claude.map(call => call.argv.slice(1, 4).join(' '))).toEqual(['plugin list --json', 'plugin marketplace update', 'plugin update --json', 'plugin update --json'])
  expect(await text(panel)).toContain('1 updated, restart to load.')
})

test('the toolbox opens on View and switching tabs draws only that tab', async ($, on) => {
  world(on)
  const panel = await openToolbox($)
  expect(await panel.find({ key: 'claudeTail' })).toBeDefined()
  expect(await panel.find({ key: 'mcp-apply' })).toBeUndefined()
  await panel.press({ key: 'tab-mcp' })
  expect(await panel.find({ key: 'claudeTail' })).toBeUndefined()
  expect(await panel.find({ key: 'mcp-apply' })).toBeDefined()
  expect(await panel.find({ key: 'tab-mcp' })).toBeUndefined()
  await panel.press({ key: 'tab-view' })
  expect(await panel.find({ key: 'claudeTail' })).toBeDefined()
})

test('more than five profiles are laid out in two columns, numbered down each column', async ($, on) => {
  const { files } = world(on, ['claude'])
  for (const name of ['c', 'd', 'e', 'f']) files[`${DIR}/${name}.json`] = CONFIG
  const panel = await openPanel($)
  /* sorted bad c d e f one two; four rows, column one holds 1-4, column two 5-7 */
  const row = async (index: number) => {
    const box = await panel.find({ key: `mcp-row-${index}` })
    return box ? JSON.stringify(box).match(/mcp-profile-[a-z]+/g) : null
  }
  expect([await row(0), await row(1), await row(2), await row(3), await row(4)]).toEqual([
    ['mcp-profile-bad', 'mcp-profile-f'], ['mcp-profile-c', 'mcp-profile-one'], ['mcp-profile-d', 'mcp-profile-two'], ['mcp-profile-e'], null,
  ])
})

test('the empty profile message names the profiles folder', async ($, on) => {
  const { files } = world(on, ['claude'])
  for (const path of Object.keys(files)) delete files[path]
  const panel = await openPanel($)
  expect(await text(panel)).toContain(`Add ${DIR}/<name>.json`)
})
