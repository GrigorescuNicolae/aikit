import { renderMermaidASCII } from './vendor/beautiful-mermaid'
import { COMMENT, FOREGROUND, ORANGE } from './palette'
import type { Segment } from './sequence'

const HEADER = /^\s*(?:flowchart|graph|stateDiagram(?:-v2)?|classDiagram|erDiagram)\b/
const SGR = /\x1b\[([\d;]*)m/g
const THEME = { fg: FOREGROUND, border: COMMENT, corner: COMMENT, line: ORANGE, arrow: ORANGE }

/** A flowchart, state, class or ER diagram laid out by beautiful-mermaid; the caller checks the width. */
export function flowchart(source: string): Segment[][] | undefined {
  if (!HEADER.test(source.replace(/^(?:\s*(?:%%.*)?\n)*/, ''))) return undefined
  let drawn: string
  try {
    drawn = renderMermaidASCII(source, { colorMode: 'truecolor', theme: THEME, paddingX: 3, paddingY: 2, boxBorderPadding: 0 })
  } catch {
    return undefined
  }
  const rows = drawn.replace(/\s+$/, '').split('\n').map(segments)
  return rows.length > 0 ? rows : undefined
}

/** Cells the widest row of a drawing takes. */
export const drawingWidth = (rows: Segment[][]) => Math.max(0, ...rows.map(row => row.reduce((sum, s) => sum + [...s.text].length, 0)))

/* One drawn line as runs of one color, trailing blanks dropped */
function segments(line: string): Segment[] {
  const result: Segment[] = []
  let color = FOREGROUND
  let at = 0
  const push = (text: string) => {
    if (text.length === 0) return
    const previous = result[result.length - 1]
    if (previous !== undefined && previous.color === color) previous.text += text
    else result.push({ text, color })
  }
  for (const match of line.matchAll(SGR)) {
    push(line.slice(at, match.index))
    at = (match.index ?? 0) + match[0].length
    const codes = (match[1] ?? '').split(';').map(Number)
    color = codes[0] === 38 && codes[1] === 2 ? `#${codes.slice(2, 5).map(n => n.toString(16).padStart(2, '0')).join('')}` : FOREGROUND
  }
  push(line.slice(at))
  const last = result[result.length - 1]
  if (last !== undefined) last.text = last.text.trimEnd()
  return result.filter(s => s.text.length > 0)
}
