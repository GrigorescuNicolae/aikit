import type { ElementTable, RenderChildren } from 'claude-code'

import { BLUE, CODE_BG, COMMENT, CYAN, FOREGROUND, GREEN, ORANGE, PURPLE, RED, YELLOW } from './palette'
import { drawingWidth, flowchart } from './flowchart'
import { sequence } from './sequence'
import type { Segment } from './sequence'

const CODE_FENCE = '```'

/* Languages the engine's highlighter draws plain: these go through `plainLine` */
const PLAIN_LANGUAGES = new Set(['', 'text', 'txt', 'plaintext', 'mermaid'])

/* Colored by line, so a hand-cut diff whose @@ counts do not add up still reads */
const DIFF_LANGUAGES = new Set(['diff', 'patch'])
const MERMAID_KEYWORDS = new Set(['sequenceDiagram', 'flowchart', 'graph', 'subgraph', 'participant', 'actor', 'Note', 'loop', 'alt', 'else', 'opt', 'par', 'end'])

/* The first word of a line: a mermaid keyword, else the name a tree row or a message starts from */
const LEAD = /^(\s*)([\p{L}\w.<>]*)/u

/* One pass over the rest: quoted text, file:line refs, arrows, tree glyphs, trailing # comment */
const PLAIN_TOKEN = /("[^"]*"|„[^”]*”)|([\w.\\/-]+\.\w+:\d+(?:[-,]\d+)*)|(-->>|->>|-->|->|=>|[→←⇒])|([├└│─]+)|(\s#\s.*$)/g

const HEADING = /^(#{1,6})\s+(.*)$/
const BULLET = /^(\s*)[-*]\s+(.*)$/
const NUMBERED = /^(\s*)(\d+)[.)]\s+(.*)$/
const QUOTE = /^\s*>\s?(.*)$/
const RULE = /^\s*([-*_])\1{2,}\s*$/
const TABLE_SEPARATOR = /^\s*\|?\s*:?-+:?\s*(\|\s*:?-+:?\s*)*\|?\s*$/

/* One pass over the inline spans: code, link, bold, italic */
const INLINE = /(`[^`]+`)|\[([^\]]+)\]\(([^)\s]+)\)|(\*\*[^*]+\*\*)|(\*(?=\S)[^*]+?(?<=\S)\*)/g

function inline(t: ElementTable, text: string) {
  const { Link, Text } = t
  const spans = []
  let position = 0

  for (const match of text.matchAll(INLINE)) {
    if (match.index > position) spans.push(text.slice(position, match.index))
    const [whole, code, linkText, linkUrl, bold, italic] = match
    if (code !== undefined) spans.push(<Text color={PURPLE}>{code.slice(1, -1)}</Text>)
    else if (linkUrl !== undefined) spans.push(<Link href={linkUrl}><Text color={CYAN}>{linkText}</Text></Link>)
    else if (bold !== undefined) spans.push(<Text bold>{bold.slice(2, -2)}</Text>)
    else if (italic !== undefined) spans.push(<Text italic>{italic.slice(1, -1)}</Text>)
    position = match.index + whole.length
  }

  if (position < text.length) spans.push(text.slice(position))
  return spans
}

function plainLine(t: ElementTable, text: string) {
  const { Text } = t
  const [, indent = '', lead = ''] = LEAD.exec(text) ?? []
  const rest = text.slice(indent.length + lead.length)
  const spans: RenderChildren[] = [indent]
  if (lead.length > 0) spans.push(<Text color={MERMAID_KEYWORDS.has(lead) ? PURPLE : BLUE}>{lead}</Text>)
  let position = 0

  for (const match of rest.matchAll(PLAIN_TOKEN)) {
    if (match.index > position) spans.push(rest.slice(position, match.index))
    const [whole, quoted, ref, arrow, , comment] = match
    const color = quoted !== undefined ? GREEN : ref !== undefined ? CYAN : arrow !== undefined ? ORANGE : COMMENT
    spans.push(<Text color={color} italic={comment !== undefined}>{whole}</Text>)
    position = match.index + whole.length
  }

  if (position < rest.length) spans.push(rest.slice(position))
  return <Text color={FOREGROUND}>{text.length === 0 ? ' ' : spans}</Text>
}

/* Hunk headers cyan, file headers dim, added green, removed red; the rest plain */
function diffLine(t: ElementTable, text: string) {
  const { Text } = t
  const color = text.startsWith('@@') ? CYAN
    : /^(---|\+\+\+) /.test(text) ? COMMENT
    : text.startsWith('+') ? GREEN
    : text.startsWith('-') ? RED
    : FOREGROUND
  return <Text color={color}>{text.length === 0 ? ' ' : text}</Text>
}

/* A mermaid block's drawing, or how wide it would have been when it does not fit */
function mermaid(source: string, columns: number, drawn?: Map<string, Segment[][]>): { rows?: Segment[][]; tooWide?: number } {
  const sequenced = sequence(source, columns)
  if (sequenced) return { rows: sequenced }
  const rows = drawn?.get(source) ?? flowchart(source)
  if (!rows) return {}
  const width = drawingWidth(rows)
  return width <= columns ? { rows } : { tooWide: width }
}

function body(t: ElementTable, language: string, source: string, columns: number, drawn?: Map<string, Segment[][]>) {
  const { Code, Text } = t
  const diagram = language === 'mermaid' ? mermaid(source, columns, drawn).rows : undefined
  if (diagram) return diagram.map(row => <Text>{row.length === 0 ? ' ' : row.map(s => <Text color={s.color} bold={s.bold}>{s.text}</Text>)}</Text>)
  if (DIFF_LANGUAGES.has(language)) return source.split('\n').map(text => diffLine(t, text))
  if (PLAIN_LANGUAGES.has(language)) return source.split('\n').map(text => plainLine(t, text))
  return <Code source={source} language={language} />
}

/* A fenced block on its own background, its language as a dim label above */
function codeBlock(t: ElementTable, language: string, source: string, columns: number, drawn?: Map<string, Segment[][]>) {
  const { Box, Text } = t
  const tooWide = language === 'mermaid' ? mermaid(source, columns - 2, drawn).tooWide : undefined
  return (
    <Box flexDirection="column">
      {language.length > 0 && <Text color={COMMENT}>{language}{tooWide !== undefined && ` · too wide to draw (${tooWide} > ${columns - 2} columns)`}</Text>}
      <Box flexDirection="column" backgroundColor={CODE_BG} paddingX={1}>
        {body(t, language, source, columns - 2, drawn)}
      </Box>
    </Box>
  )
}

function line(t: ElementTable, text: string, columns: number) {
  const { Text } = t

  const heading = HEADING.exec(text)
  if (heading) {
    /* Intensity drops with depth: # underlined yellow, ## yellow, ###+ cyan */
    const [, hashes = '', body = ''] = heading
    return <Text bold underline={hashes.length === 1} color={hashes.length <= 2 ? YELLOW : CYAN}>{body}</Text>
  }

  if (RULE.test(text)) return <Text color={COMMENT}>{'─'.repeat(columns)}</Text>

  const quote = QUOTE.exec(text)
  if (quote) return <Text><Text color={COMMENT}>▎ </Text><Text italic dimColor>{inline(t, quote[1] ?? '')}</Text></Text>

  const bullet = BULLET.exec(text)
  if (bullet) return <Text>{bullet[1]}<Text color={CYAN}>•</Text> {inline(t, bullet[2] ?? '')}</Text>

  const numbered = NUMBERED.exec(text)
  if (numbered) return <Text>{numbered[1]}<Text color={CYAN}>{numbered[2]}.</Text> {inline(t, numbered[3] ?? '')}</Text>

  return <Text>{text.length === 0 ? ' ' : inline(t, text)}</Text>
}

/** Light markdown in the Tokyo Night colors; code fences go to `codeBlock`, tables to the engine's Markdown. */
/** `drawn`: flowcharts already laid out by mermaid-ascii, by source; the rest fall back to the built-in renderers. */
export function markdown(t: ElementTable, raw: string, columns: number, drawn?: Map<string, Segment[][]>) {
  const { Box, Markdown } = t
  const lines = raw.replace(/\r\n/g, '\n').split('\n')
  const rows = []

  for (let index = 0; index < lines.length; index++) {
    const current = lines[index] ?? ''

    if (current.trimStart().startsWith(CODE_FENCE)) {
      const language = current.trimStart().slice(CODE_FENCE.length).trim()
      const code = []
      while (++index < lines.length && !(lines[index] ?? '').trimStart().startsWith(CODE_FENCE)) code.push(lines[index])
      rows.push(codeBlock(t, language, code.join('\n'), columns, drawn))
      continue
    }

    if (current.includes('|') && TABLE_SEPARATOR.test(lines[index + 1] ?? '')) {
      const table = [current]
      while (index + 1 < lines.length && (lines[index + 1] ?? '').includes('|')) table.push(lines[++index] ?? '')
      rows.push(<Markdown text={table.join('\n')} />)
      continue
    }

    rows.push(line(t, current, columns))
  }

  return <Box flexDirection="column">{rows}</Box>
}
