import type { EngineInterface } from 'claude-code'

import type { SetupTool } from '../types'
import { COMMENT, FOREGROUND, ORANGE } from './palette'
import type { Segment } from './sequence'

/* What the toolbox can use from the machine. One entry today; each new one is a row in the Setup tab. */
export const TOOLS = [
  {
    key: 'mermaid-ascii',
    label: 'mermaid-ascii · AlexanderGrooff (Go)',
    purpose: 'Draws mermaid flowcharts in Pro View',
    repo: 'AlexanderGrooff/mermaid-ascii',
  },
] as const

const BINARY = 'mermaid-ascii'
const FLOWCHART = /^\s*(?:flowchart|graph)\b/
const ARROWHEADS = new Set([...'▲▼◄►'])

const slashes = (path: string) => path.replace(/\\/g, '/').replace(/\/+$/, '')

async function platform($: EngineInterface) {
  if ((await $.env.get('OS')) === 'Windows_NT') return { os: 'Windows', exe: '.exe' }
  const uname = await $.process.run(['uname', '-sm'], { timeoutMs: 5_000 }).catch(() => null)
  const [os = '', arch = ''] = (uname?.stdout ?? '').trim().split(/\s+/)
  return { os: os === 'Darwin' ? 'Darwin' : 'Linux', arch: arch === 'aarch64' ? 'arm64' : arch, exe: '' }
}

/* Where the toolbox installs a binary it downloads: a folder of its own, so PATH need not change */
async function binDir($: EngineInterface) {
  const home = (await $.env.get('HOME')) || (await $.env.get('USERPROFILE'))
  if (!home) throw new Error('Cannot locate the home directory.')
  return `${slashes(home)}/.claude/toolbox/bin`
}

/** The binary to run: the toolbox's own copy first, then the one on PATH. */
async function locate($: EngineInterface): Promise<string | undefined> {
  const { exe } = await platform($)
  const own = `${await binDir($)}/${BINARY}${exe}`
  if (await $.fs.exists(own)) return own
  const probe = await $.process.run([BINARY, '--help'], { timeoutMs: 5_000 }).catch(() => null)
  return probe?.exitCode === 0 ? BINARY : undefined
}

/** One row of the Setup tab: whether the tool is there, and from where. */
export async function inspect($: EngineInterface): Promise<SetupTool[]> {
  const path = await locate($)
  return [{ key: 'mermaid-ascii', installed: path !== undefined, path }]
}

/** Downloads the latest release into ~/.claude/toolbox/bin; no Go, no PATH change. */
export async function install($: EngineInterface) {
  const { os, arch, exe } = await platform($)
  const archMap: Record<string, string> = { x86_64: 'x86_64', amd64: 'x86_64', arm64: 'arm64', i386: 'i386', i686: 'i386' }
  const assetArch = os === 'Windows' ? 'x86_64' : archMap[arch ?? ''] ?? arch
  const archive = `mermaid-ascii_${os}_${assetArch}.${os === 'Windows' ? 'zip' : 'tar.gz'}`
  const url = `https://github.com/${TOOLS[0].repo}/releases/latest/download/${archive}`
  const dir = await binDir($)
  const file = `${dir}/${archive}`
  const steps: string[][] = [
    ['mkdir', '-p', dir],
    ['curl', '-fsSL', '-o', file, url],
    ['tar', '-xf', file, '-C', dir, `${BINARY}${exe}`],
  ]
  if (os === 'Windows') steps[0] = ['powershell', '-NoProfile', '-Command', `New-Item -ItemType Directory -Force -Path '${dir}' | Out-Null`]
  for (const argv of steps) {
    const result = await $.process.run(argv, { timeoutMs: 120_000 })
    if (result.exitCode !== 0) throw new Error(`${argv[0]} failed: ${(result.stderr || result.stdout).trim().split('\n')[0] ?? ''}`)
  }
  await $.process.run(os === 'Windows' ? ['cmd', '/c', 'del', file.replace(/\//g, '\\')] : ['rm', '-f', file], { timeoutMs: 10_000 }).catch(() => null)
  return `${BINARY} installed in ${dir}`
}

/* Drawn flowcharts by source, for the session: a redraw never runs the binary twice */
const drawnCache = new Map<string, Segment[][] | null>()

/** Every mermaid flowchart fence in `text`, drawn by mermaid-ascii where it is installed; what it cannot draw is left out. */
export async function drawFlowcharts($: EngineInterface, text: string, columns: number): Promise<Map<string, Segment[][]>> {
  const drawn = new Map<string, Segment[][]>()
  const sources = [...text.replace(/\r\n/g, '\n').matchAll(/```mermaid\n([\s\S]*?)\n```/g)].map(match => match[1] ?? '').filter(source => FLOWCHART.test(source))
  if (sources.length === 0) return drawn
  let binary: string | undefined | null = null
  for (const source of sources) {
    if (!drawnCache.has(source)) {
      if (binary === null) binary = await locate($)
      if (binary === undefined) return drawn
      const result = await $.process.run([binary, '-f', '-', '-x', '3', '-y', '2', '-p', '0'], { stdin: source, timeoutMs: 5_000 }).catch(() => null)
      drawnCache.set(source, result?.exitCode === 0 && /[┌│]/.test(result.stdout) ? result.stdout.replace(/\s+$/, '').split('\n').map(segments) : null)
    }
    const rows = drawnCache.get(source)
    if (rows && Math.max(...rows.map(row => row.reduce((sum, s) => sum + [...s.text].length, 0))) <= columns) drawn.set(source, rows)
  }
  return drawn
}

/* Words bright, arrowheads orange, the lines dim */
function segments(line: string): Segment[] {
  const result: Segment[] = []
  for (const char of line.trimEnd()) {
    const color = ARROWHEADS.has(char) ? ORANGE : /[─│┌┐└┘├┤┬┴┼╭╮╰╯┄┆·\s]/.test(char) ? COMMENT : FOREGROUND
    const previous = result[result.length - 1]
    if (previous !== undefined && previous.color === color) previous.text += char
    else result.push({ text: char, color })
  }
  return result
}
