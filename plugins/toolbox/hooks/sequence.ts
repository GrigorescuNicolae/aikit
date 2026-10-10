import { BLUE, COMMENT, FOREGROUND, ORANGE, PURPLE, YELLOW } from './palette'

export type Segment = { text: string; color: string; bold?: boolean }

type Step =
  | { kind: 'message'; from: number; to: number; dashed: boolean; label: string }
  | { kind: 'note'; at: number; label: string }
  | { kind: 'block'; label: string }
  | { kind: 'end' }

const HEADER = /^\s*sequenceDiagram\s*$/
const IGNORED = /^\s*(autonumber|activate|deactivate|%%)/
const PARTICIPANT = /^\s*(?:participant|actor)\s+(\S+)(?:\s+as\s+(.+?))?\s*$/
const MESSAGE = /^\s*([^\s:>-]+)\s*(--?>>|--?>|--?x|--?\))\s*[+-]?\s*([^\s:]+)\s*:\s*(.*)$/
const NOTE = /^\s*Note\s+(?:over|left of|right of)\s+([^,:]+?)\s*(?:,\s*[^:]+?)?\s*:\s*(.*)$/
const BLOCK = /^\s*(loop|alt|else|opt|par|and|critical|break|rect)\b\s*(.*)$/
const END = /^\s*end\s*$/

const MARGIN = 2
const MIN_GAP = 6

/** A sequenceDiagram as lifelines and arrows, or undefined when the source holds anything this does not draw or it does not fit. */
export function sequence(source: string, columns: number): Segment[][] | undefined {
  const lines = source.replace(/\r\n/g, '\n').split('\n').filter(line => /\S/.test(line))
  if (!HEADER.test(lines[0] ?? '')) return undefined

  const ids: string[] = []
  const labels: string[] = []
  const indexOf = (id: string, label = id) => {
    const found = ids.indexOf(id)
    if (found >= 0) return found
    ids.push(id)
    labels.push(label)
    return ids.length - 1
  }

  const steps: Step[] = []
  for (const line of lines.slice(1)) {
    let match: RegExpExecArray | null
    if (IGNORED.test(line)) continue
    else if ((match = PARTICIPANT.exec(line))) indexOf(match[1] ?? '', match[2])
    else if ((match = MESSAGE.exec(line))) steps.push({ kind: 'message', from: indexOf(match[1] ?? ''), to: indexOf(match[3] ?? ''), dashed: (match[2] ?? '').startsWith('--'), label: match[4] ?? '' })
    else if ((match = NOTE.exec(line))) steps.push({ kind: 'note', at: indexOf(match[1] ?? ''), label: match[2] ?? '' })
    else if (END.test(line)) steps.push({ kind: 'end' })
    else if ((match = BLOCK.exec(line))) steps.push({ kind: 'block', label: `${match[1]} ${match[2] ?? ''}`.trim() })
    else return undefined
  }
  if (ids.length === 0) return undefined

  /* Gaps between neighbouring lifelines: wide enough for the labels and every message spanning them */
  const gaps = labels.slice(1).map((label, i) => Math.max(MIN_GAP, Math.ceil((labels[i] ?? '').length / 2) + Math.floor(label.length / 2) + 3))
  for (const step of steps) {
    if (step.kind !== 'message') continue
    const [left, right] = [Math.min(step.from, step.to), Math.max(step.from, step.to)]
    if (left === right) {
      if (right < gaps.length) gaps[right] = Math.max(gaps[right] ?? 0, step.label.length + 6)
      continue
    }
    const span = gaps.slice(left, right).reduce((sum, gap) => sum + gap, 0)
    const deficit = step.label.length + 4 - span
    if (deficit > 0) gaps[right - 1] = (gaps[right - 1] ?? 0) + deficit
  }

  const xs = [MARGIN + Math.floor((labels[0] ?? '').length / 2)]
  for (const gap of gaps) xs.push((xs[xs.length - 1] ?? 0) + gap)
  const last = (xs[xs.length - 1] ?? 0) + Math.ceil((labels[labels.length - 1] ?? '').length / 2)
  const width = Math.max(last, ...steps.map(step =>
    step.kind === 'note' ? (xs[step.at] ?? 0) + step.label.length + 3
      : step.kind === 'message' && step.from === step.to ? (xs[step.from] ?? 0) + step.label.length + 5
        : step.kind === 'block' ? step.label.length + 2
          : 0)) + 1
  if (width > columns) return undefined

  const rows: Segment[][] = []
  const canvas = () => {
    const chars = Array<string>(width).fill(' ')
    const colors = Array<string>(width).fill(COMMENT)
    for (const x of xs) chars[x] = '│'
    const put = (x: number, text: string, color: string) => [...text].forEach((char, i) => {
      if (x + i < width) { chars[x + i] = char; colors[x + i] = color }
    })
    const flush = () => rows.push(segments(chars, colors))
    return { put, flush }
  }

  const header = canvas()
  labels.forEach((label, i) => header.put((xs[i] ?? 0) - Math.floor(label.length / 2), label, BLUE))
  header.flush()
  rows[0] = (rows[0] ?? []).map(segment => ({ ...segment, bold: segment.color === BLUE }))
  canvas().flush()

  for (const step of steps) {
    if (step.kind === 'block' || step.kind === 'end') {
      const row = canvas()
      row.put(0, step.kind === 'end' ? '└ end' : `┌ ${step.label}`, PURPLE)
      row.flush()
      continue
    }

    if (step.kind === 'note') {
      const row = canvas()
      row.put((xs[step.at] ?? 0) + 2, step.label, YELLOW)
      row.flush()
      continue
    }

    const [from, to] = [xs[step.from] ?? 0, xs[step.to] ?? 0]
    const line = step.dashed ? '╌' : '─'
    const label = canvas()

    if (from === to) {
      label.put(from + 4, step.label, FOREGROUND)
      label.flush()
      const out = canvas()
      out.put(from, `├${line}┐`, ORANGE)
      out.flush()
      const back = canvas()
      back.put(from, '│◀┘', ORANGE)
      back.flush()
      continue
    }

    label.put(Math.min(from, to) + 2, step.label, FOREGROUND)
    label.flush()
    const arrow = canvas()
    const length = Math.abs(to - from) - 1
    arrow.put(Math.min(from, to), from < to ? `├${line.repeat(length - 1)}▶` : `│◀${line.repeat(length - 1)}┤`, ORANGE)
    arrow.flush()
  }

  canvas().flush()
  return rows
}

/* Runs of one color, trailing blanks dropped */
function segments(chars: string[], colors: string[]): Segment[] {
  const end = chars.join('').trimEnd().length
  const result: Segment[] = []
  for (let i = 0; i < end; i++) {
    const color = colors[i] ?? COMMENT
    const previous = result[result.length - 1]
    if (previous !== undefined && previous.color === color) previous.text += chars[i]
    else result.push({ text: chars[i] ?? ' ', color })
  }
  return result
}
