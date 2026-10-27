import type { EngineInterface } from 'claude-code'
import type { AutoStarting, McpDiscovery, McpMode, McpProfile } from '../types'

export const MCP_MODES: { value: McpMode; label: string }[] = [
  { value: 'auto', label: 'Auto' },
  { value: 'bypassPermissions', label: 'Skip permissions' },
]

export const normalizeMcpMode = (value: unknown): McpMode => value === 'bypassPermissions' ? 'bypassPermissions' : 'auto'

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i
const profileName = (name: string) => /^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$/.test(name)
const object = (value: unknown): value is Record<string, unknown> => typeof value === 'object' && value !== null && !Array.isArray(value)
const slashes = (path: string) => path.replace(/\\/g, '/').replace(/\/+$/, '')
/* one argument for a POSIX shell or fish, both of which read 'a'\''b' as a'b */
const quote = (arg: string) => `'${arg.replace(/'/g, `'\\''`)}'`
/* one argument for PowerShell, which reads 'a''b' as a'b */
const psQuote = (arg: string) => `'${arg.replace(/'/g, `''`)}'`
/* a Windows command line split into arguments: whitespace separates them outside double quotes, which are dropped */
export const commandLineArgs = (line: string) => [...line.matchAll(/(?:[^\s"]|"[^"]*")+/g)].map(match => match[0].replace(/"/g, ''))
export const errorText = (error: unknown) => error instanceof Error ? error.message : String(error)
export const profileIdentity = (name: string) => name.toLowerCase()

/* terminals tried in order when $TERMINAL is unset, with the arguments that precede the command */
const TERMINALS: [string, string[]][] = [
  ['kitty', []], ['ghostty', ['-e']], ['wezterm', ['start', '--']], ['konsole', ['-e']],
  ['alacritty', ['-e']], ['foot', []], ['gnome-terminal', ['--']], ['xterm', ['-e']],
]

/* variables this Claude sets for its own children, which would make the new instance think it runs inside this one */
const CHILD_ENV = ['CLAUDECODE', 'CLAUDE_CODE_ENTRYPOINT', 'CLAUDE_CODE_SESSION_ID', 'CLAUDE_CODE_CHILD_SESSION', 'CLAUDE_CODE_SESSION_ATTENDED', 'CLAUDE_PID', 'CLAUDE_CODE_MESSAGING_SOCKET', 'CLAUDE_CODE_MESSAGING_TOKEN', 'CLAUDE_CODE_EXECPATH', 'CLAUDE_EFFORT']

async function isWindows($: EngineInterface) {
  return (await $.env.get('OS')) === 'Windows_NT'
}

async function home($: EngineInterface) {
  const dir = (await $.env.get('HOME')) || (await $.env.get('USERPROFILE'))
  if (!dir) throw new Error('Cannot locate the home directory.')
  return slashes(dir)
}

async function configRoot($: EngineInterface) {
  return slashes((await $.env.get('CLAUDE_CONFIG_DIR')) || `${await home($)}/.claude`)
}

/* PowerShell's parent: Claude starts every command of this mod itself, so the parent is this Claude */
const PARENT = '(Get-CimInstance Win32_Process -Filter "ProcessId=$PID").ParentProcessId'

/* the command line this Claude was started with; empty where it cannot be read */
async function launchArguments($: EngineInterface) {
  if (await isWindows($)) {
    const result = await $.process.run(['powershell', '-NoProfile', '-Command', `(Get-CimInstance Win32_Process -Filter "ProcessId=$(${PARENT})").CommandLine`], { timeoutMs: 15_000 }).catch(() => null)
    return result?.exitCode === 0 ? commandLineArgs(result.stdout.trim()) : []
  }
  const result = await $.process.run(['sh', '-c', 'cat "/proc/$PPID/cmdline"'], { timeoutMs: 5_000 }).catch(() => null)
  return result?.exitCode === 0 ? result.stdout.split('\0').filter(Boolean) : []
}

async function claudePid($: EngineInterface) {
  const result = await $.process.run(await isWindows($) ? ['powershell', '-NoProfile', '-Command', PARENT] : ['sh', '-c', 'echo $PPID'], { timeoutMs: 15_000 })
  return result.stdout.trim()
}

/* profile names this Claude was started with: every --mcp-config file inside the profiles folder */
export function selectedProfiles(argv: readonly string[], dir: string) {
  const selected: string[] = []
  const take = (path: string) => {
    const file = slashes(path)
    const slash = file.lastIndexOf('/')
    if (profileIdentity(file.slice(0, slash)) === profileIdentity(slashes(dir)) && /\.json$/i.test(file)) selected.push(file.slice(slash + 1, -5))
  }
  for (let i = 0; i < argv.length; i++) {
    if (argv[i]!.startsWith('--mcp-config=')) take(argv[i]!.slice('--mcp-config='.length))
    else if (argv[i] === '--mcp-config') while (argv[i + 1] !== undefined && !argv[i + 1]!.startsWith('-')) take(argv[++i]!)
  }
  return selected
}

export async function inspectLaunch($: EngineInterface): Promise<McpDiscovery> {
  const profilesDir = `${await configRoot($)}/mcp-profiles`
  const restart = !!(await $.env.get('ORCA_TERMINAL_HANDLE'))
  return { profilesDir, selected: selectedProfiles(await launchArguments($), profilesDir), restart }
}

export async function mcpProfiles($: EngineInterface, dir: string): Promise<McpProfile[]> {
  if (!(await $.fs.exists(dir))) return []
  const entries = (await $.fs.list(dir)).filter(entry => entry.kind === 'file' && /\.json$/i.test(entry.name))
  const profiles = await Promise.all(entries.map(async entry => {
    const name = entry.name.slice(0, -5)
    if (!profileName(name)) return { name, error: 'Unsupported profile name' }
    if (entries.filter(other => profileIdentity(other.name) === profileIdentity(entry.name)).length !== 1) return { name, error: 'Ambiguous profile name' }
    try {
      const config: unknown = JSON.parse(await $.fs.read(`${dir}/${entry.name}`))
      if (!object(config) || !object(config.mcpServers) || Object.keys(config.mcpServers).length === 0) throw new Error('Missing mcpServers')
      return { name }
    } catch {
      return { name, error: 'Invalid MCP profile' }
    }
  }))
  return profiles.sort((a, b) => a.name.localeCompare(b.name))
}

/* servers ~/.claude.json starts in every session: the user block and each project's own (local scope) */
export async function autoStarting($: EngineInterface): Promise<AutoStarting[]> {
  const path = `${await home($)}/.claude.json`
  if (!(await $.fs.exists(path))) return []
  const data: unknown = JSON.parse(await $.fs.read(path))
  if (!object(data)) return []
  const found: AutoStarting[] = Object.keys(object(data.mcpServers) ? data.mcpServers : {}).map(name => ({ name, scope: 'user' }))
  for (const [project, node] of Object.entries(object(data.projects) ? data.projects : {})) {
    if (object(node) && object(node.mcpServers)) for (const name of Object.keys(node.mcpServers)) found.push({ name, scope: 'local', project })
  }
  return found
}

/* a server config as JSON with sorted keys, empty env/headers left out, so equal configs compare equal */
function canonical(config: Record<string, unknown>): string {
  const sort = (value: unknown): unknown => Array.isArray(value) ? value.map(sort)
    : object(value) ? Object.fromEntries(Object.keys(value).sort().filter(key => !(object(value[key]) && Object.keys(value[key] as object).length === 0)).map(key => [key, sort(value[key])])) : value
  return JSON.stringify(sort({ type: 'stdio', ...config }))
}

/* moves one auto-starting server into a profile of its own; `claude mcp remove` then drops it from ~/.claude.json */
export async function importServer($: EngineInterface, dir: string, server: AutoStarting) {
  if (!profileName(server.name)) throw new Error(`Unsupported profile name: ${server.name}`)
  const target = `${dir}/${server.name}.json`
  const data = JSON.parse(await $.fs.read(`${await home($)}/.claude.json`)) as Record<string, any>
  const config = server.scope === 'user' ? data.mcpServers?.[server.name] : data.projects?.[server.project!]?.mcpServers?.[server.name]
  if (!object(config)) throw new Error(`${server.name} no longer auto-starts.`)
  if (await $.fs.exists(target)) {
    /* the same server already a profile: only stop it starting by itself */
    const existing = (JSON.parse(await $.fs.read(target)) as Record<string, any>).mcpServers?.[server.name]
    if (!object(existing) || canonical(existing) !== canonical(config)) throw new Error(`Profile ${server.name} already exists with another config.`)
  } else await $.fs.write(target, `${JSON.stringify({ mcpServers: { [server.name]: config } }, null, 2)}\n`)
  const removed = await $.process.run(['claude', 'mcp', 'remove', server.name, '-s', server.scope], { cwd: server.project, timeoutMs: 30_000 })
  if (removed.exitCode !== 0) throw new Error(removed.stderr.trim() || `claude mcp remove ${server.name} failed; the profile was written.`)
}

/* the reverse of importServer: a profile's servers start in every session again (`claude mcp add-json -s user`), then the profile is deleted */
export async function restoreProfile($: EngineInterface, dir: string, name: string) {
  if (!profileName(name)) throw new Error(`Unsupported profile name: ${name}`)
  const file = `${dir}/${name}.json`
  const servers = (JSON.parse(await $.fs.read(file)) as Record<string, any>).mcpServers
  if (!object(servers) || Object.keys(servers).length === 0) throw new Error(`Profile ${name} has no mcpServers.`)
  const path = `${await home($)}/.claude.json`
  const data = await $.fs.exists(path) ? JSON.parse(await $.fs.read(path)) as Record<string, any> : {}
  const missing = Object.entries(servers).filter(([server, config]) => {
    const existing = data.mcpServers?.[server]
    if (existing === undefined) return true
    if (!object(existing) || !object(config) || canonical(existing) !== canonical(config)) throw new Error(`${server} already starts by itself with another config.`)
    return false
  })
  for (const [server, config] of missing) {
    const added = await $.process.run(['claude', 'mcp', 'add-json', server, JSON.stringify(config), '-s', 'user'], { timeoutMs: 30_000 })
    if (added.exitCode !== 0) throw new Error(added.stderr.trim() || added.stdout.trim() || `claude mcp add-json ${server} failed.`)
  }
  const removed = await $.process.run(await isWindows($) ? ['powershell', '-NoProfile', '-Command', `Remove-Item -LiteralPath ${psQuote(file)}`] : ['rm', '-f', '--', file], { timeoutMs: 15_000 })
  if (removed.exitCode !== 0) throw new Error(removed.stderr.trim() || `${name} starts by itself now, but its profile could not be deleted.`)
}

/* argv that opens claude in a new terminal window and returns at once */
async function terminalCommand($: EngineInterface, claude: string[]) {
  if (await isWindows($)) return ['powershell', '-NoProfile', '-Command',
    `Remove-Item ${CHILD_ENV.map(name => `Env:${name}`).join(',')} -ErrorAction Ignore; Start-Process claude -ArgumentList ${psQuote(claude.map(arg => `"${arg}"`).join(' '))}`]
  const command = ['env', ...CHILD_ENV.flatMap(name => ['-u', name]), 'claude', ...claude]
  const preferred = await $.env.get('TERMINAL')
  for (const [name, prefix] of preferred ? [[preferred, TERMINALS.find(([known]) => known === preferred)?.[1] ?? ['-e']] as [string, string[]]] : TERMINALS) {
    const found = await $.process.run(['sh', '-c', 'command -v "$1"', 'sh', name], { timeoutMs: 5_000 }).catch(() => null)
    if (found?.exitCode === 0) return ['sh', '-c', 'setsid -f "$@" >/dev/null 2>&1 </dev/null', 'sh', name, ...prefix, ...command]
  }
  throw new Error('No terminal found. Set $TERMINAL to the one to open.')
}

export async function openMcpSession($: EngineInterface, discovery: McpDiscovery, profiles: string[], permissionMode: McpMode) {
  if (!MCP_MODES.some(mode => mode.value === permissionMode)) throw new Error('Choose a permission mode.')
  const sessionId = await $.session.id()
  if (!UUID.test(sessionId)) throw new Error('This session has no resumable ID.')
  for (const name of profiles) if (!profileName(name)) throw new Error(`Unsupported profile name: ${name}`)
  const claude = [
    ...(profiles.length ? ['--mcp-config', ...profiles.map(name => `${discovery.profilesDir}/${name}.json`)] : []),
    '--resume', sessionId, ...(discovery.restart ? [] : ['--fork-session']), '--model', await $.session.model(),
    ...(permissionMode === 'bypassPermissions' ? ['--dangerously-skip-permissions'] : ['--permission-mode', 'auto']),
  ]
  const cwd = await $.session.cwd()
  if (discovery.restart) return restartInOrca($, claude, cwd, profiles)
  const result = await $.process.run(await terminalCommand($, claude), { cwd, timeoutMs: 15_000 })
  if (result.exitCode !== 0) throw new Error(result.stderr.trim() || 'The new Claude instance could not start.')
}

/*
 * inside Orca, a true restart under the same session ID: a new tab in this worktree waits for this Claude to exit,
 * then resumes it; this tab is closed last, which ends this process. The wait keeps two instances from ever
 * writing the same transcript. The command is typed into the tab's login shell, so it hands over to sh;
 * on Windows the tab is PowerShell.
 */
async function restartInOrca($: EngineInterface, claude: string[], cwd: string, profiles: string[]) {
  const self = await $.env.get('ORCA_TERMINAL_HANDLE')
  const pid = await claudePid($)
  if (!self || !/^\d+$/.test(pid)) throw new Error('Cannot identify this Claude process.')
  const windows = await isWindows($)
  const wait = 'while kill -0 "$1" 2>/dev/null; do sleep 0.2; done; shift; exec claude "$@"'
  const command = windows ? `Wait-Process -Id ${pid} -ErrorAction Ignore; & claude ${claude.map(psQuote).join(' ')}` : ['sh', '-c', wait, 'sh', pid, ...claude].map(quote).join(' ')
  const title = profiles.length ? `claude: ${profiles.join(', ')}` : 'claude'
  const created = await $.process.run(['orca', 'terminal', 'create', '--worktree', 'current', '--json', '--title', title, ...(windows ? ['--shell', 'powershell.exe'] : []), '--command', command], { cwd, timeoutMs: 20_000 })
  if (created.exitCode !== 0) throw new Error(created.stderr.trim() || 'Orca could not open a new tab.')
  const handle = /"handle"\s*:\s*"(term_[^"]+)"/.exec(created.stdout)?.[1]
  if (!handle) throw new Error('Orca did not name the new tab; this instance stays open.')
  await $.process.run(['orca', 'terminal', 'switch', '--terminal', handle], { cwd, timeoutMs: 10_000 }).catch(() => null)
  await $.process.run(['orca', 'terminal', 'close', '--terminal', self], { cwd, timeoutMs: 10_000 }).catch(() => null)
}

/* refreshes the marketplaces, then updates every installed plugin: what `plugins` did from the shell */
export async function updatePlugins($: EngineInterface) {
  const listed = await $.process.run(['claude', 'plugin', 'list', '--json'], { timeoutMs: 60_000 })
  if (listed.exitCode !== 0) throw new Error(listed.stderr.trim() || 'claude plugin list failed.')
  const plugins = JSON.parse(listed.stdout || '[]') as { id: string; scope?: string }[]
  await $.process.run(['claude', 'plugin', 'marketplace', 'update'], { timeoutMs: 300_000 })
  const updated: string[] = []
  const failed: string[] = []
  for (const plugin of plugins) {
    const result = await $.process.run(['claude', 'plugin', 'update', '--json', plugin.id, '--scope', plugin.scope ?? 'user'], { timeoutMs: 300_000 })
    const outcome = result.stdout.trim().split('\n').reverse().map(line => { try { return JSON.parse(line) } catch { return null } }).find(Boolean) ?? {}
    if (outcome.updateOutcome === 'updated') updated.push(`${plugin.id} ${outcome.oldVersion} → ${outcome.newVersion}`)
    else if (result.exitCode !== 0 || (outcome.outcome !== undefined && outcome.outcome !== 'ok')) failed.push(plugin.id)
  }
  return { total: plugins.length, updated, failed }
}
