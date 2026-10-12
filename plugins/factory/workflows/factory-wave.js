export const meta = {
  name: 'factory-wave',
  description: 'Drain one factory wave: pre-flight, classify, then build → qa → review per card. Never merges.',
  whenToUse: 'Launched by /factory run with args from factory-plan. Not for ad-hoc use.',
  phases: [
    { title: 'Pre-flight', detail: 'per Ready card: already done? in progress? file overlap? unclear? too big?' },
    { title: 'Classify', detail: 'kind (feature | bug | qa) and complexity per Ready card, picks the model' },
    { title: 'Build', detail: 'factory-build: worktree, test-first change, draft PR' },
    { title: 'QA', detail: 'factory-qa: acceptance criteria, test gaps, evidence' },
    { title: 'Review', detail: 'factory-review: independent review, truth-check, PR ready for a human merge' },
  ],
}

// Ported from EricTechPro/super-board's workflows/super-board-wave.js (MIT), without
// the merge gate, the GitHub halt plumbing and the Codex backend.
//
// args = {
//   configPath: '<repo>/.claude/factory/config.json',
//   cards: [{ number, status, title, lane, labels }],   // factory-plan's `cards`
//   tier: 'low' | 'medium' | 'high',                    // optional, default 'medium'
// }
// The board is the loop state: a card whose lane does not return `advanced` stops here,
// and the next wave picks it up from whatever column it landed in.

// The harness can deliver `args` as a JSON string.
const input = (() => {
  if (typeof args !== 'string') return args
  try { return JSON.parse(args) } catch { return args }
})()
if (!input || !Array.isArray(input.cards) || !input.configPath) {
  throw new Error('factory-wave needs args {configPath, cards:[{number,status,title,lane}]}')
}
const tier = input.tier || 'medium'
if (!['low', 'medium', 'high'].includes(tier)) throw new Error(`factory-wave: unknown tier "${tier}"`)

const labelsOf = (card) => (card.labels || []).map((l) => String(l).toLowerCase())
const readyLane = (card) => card.lane || (labelsOf(card).includes('qa') ? 'qa' : 'build')

const CLASSIFY_SCHEMA = {
  type: 'object',
  properties: {
    kind: { type: 'string', enum: ['feature', 'bug', 'qa'] },
    complexity: { type: 'string', enum: ['low', 'medium', 'high'] },
  },
  required: ['kind', 'complexity'],
}

const STAGE_SCHEMA = {
  type: 'object',
  properties: {
    status: { type: 'string', enum: ['advanced', 'bounced', 'blocked', 'human-gate', 'failed'] },
    column: { type: 'string' },
    detail: { type: 'string' },
    prUrl: { type: 'string' },
    branch: { type: 'string' },
  },
  required: ['status', 'column', 'detail'],
}

const PREFLIGHT_SCHEMA = {
  type: 'object',
  properties: {
    verdicts: {
      type: 'array',
      items: {
        type: 'object',
        properties: {
          number: { type: 'integer' },
          verdict: { type: 'string', enum: ['proceed', 'hold', 'sequence', 'skipped'] },
          column: { type: 'string' },
          blockedBy: { type: 'array', items: { type: 'integer' } },
          detail: { type: 'string' },
        },
        required: ['number', 'verdict', 'detail'],
      },
    },
  },
  required: ['verdicts'],
}

const LANE = {
  build: { skill: 'factory:factory-build', phase: 'Build' },
  qa: { skill: 'factory:factory-qa', phase: 'QA' },
  review: { skill: 'factory:factory-review', phase: 'Review' },
}

const CONTEXT = [
  `Config: ${input.configPath} (read it for base_branch, owner_login and the lane limits).`,
  `Commands on your PATH: factory-board (move cards: factory-board --config ${input.configPath} move <issue> <Status>), factory-pr-body, factory-preflight.`,
  `You run unattended: never call AskUserQuestion, never wait for a person. A decision that is not yours is a human gate.`,
]

const lanePrompt = (lane, card) => [
  `Run the ${lane} lane of the factory pipeline for issue #${card.number} ("${card.title}").`,
  `First call the Skill tool with "${LANE[lane].skill}" (or "${LANE[lane].skill.split(':')[1]}" if that name is not found) and follow it exactly.`,
  ...CONTEXT,
  ...(lane === 'qa' && card.status === 'Ready'
    ? [`This card is labelled qa: it skips the Builder. Move it Ready → QA yourself, create the issue branch from the base branch, and test what already exists.`]
    : []),
  ``,
  `Report your exit via structured output:`,
  `- advanced: the card moved forward (Building → QA, QA → Review, or the review finished and the PR is ready for a human merge; that card stays in Review)`,
  `- bounced: the card moved back (QA fail → Ready, review → Ready or QA)`,
  `- blocked or human-gate: you wrote the Block template and moved the card to Blocked`,
  `- failed: you could not finish the lane; say why in detail`,
  `column = the column the card is in now. detail = one line. Include prUrl and branch when they exist.`,
].join('\n')

// Card complexity picks the model; undefined inherits the session model.
const LADDERS = {
  low: { low: 'haiku', medium: 'sonnet', high: 'opus' },
  medium: { low: 'sonnet', medium: 'opus', high: undefined },
  high: { low: 'opus', medium: 'opus', high: 'opus' },
}
const ladder = LADDERS[tier]
const tierFor = (cls) => (cls ? ladder[cls.complexity] : undefined)
const classifyModel = tier === 'high' ? 'sonnet' : 'haiku'

const runLane = async (lane, card, model, history) => {
  const r = await agent(lanePrompt(lane, card), {
    label: `${lane}:#${card.number}`,
    phase: LANE[lane].phase,
    schema: STAGE_SCHEMA,
    ...(model ? { model } : {}),
  })
  const result = r || { status: 'failed', column: 'unknown', detail: `${lane} agent returned no result` }
  history.push({ lane, ...result })
  return result
}

// Pre-flight: one cheap agent per batch, so factory-preflight's list reads are paid
// once per batch, not once per card. A card with no verdict is skipped, never built unchecked.
const PREFLIGHT_BATCH = 5
const preflightModel = tier === 'low' ? 'haiku' : 'sonnet'
const preflightPrompt = (batch) => [
  `Builder pre-flight for issues ${batch.map((c) => `#${c.number} ("${c.title}")`).join(', ')}. You write no code.`,
  `Run \`factory-preflight --guide\` and follow the rules it prints exactly.`,
  ...CONTEXT,
  `Other cards in this wave: ${JSON.stringify(input.cards.map(({ number, status, title }) => ({ number, status, title })))}`,
  `Return one verdict per issue: proceed | hold | sequence | skipped. Never drop a card silently.`,
].join('\n')

const ready = input.cards.filter((c) => c.status === 'Ready' && readyLane(c) === 'build')
const verdicts = new Map()
const batches = []
for (let i = 0; i < ready.length; i += PREFLIGHT_BATCH) batches.push(ready.slice(i, i + PREFLIGHT_BATCH))
await Promise.all(batches.map(async (batch) => {
  const r = await agent(preflightPrompt(batch), {
    label: `preflight:${batch.map((c) => '#' + c.number).join(',')}`,
    phase: 'Pre-flight',
    model: preflightModel,
    schema: PREFLIGHT_SCHEMA,
  })
  for (const v of (r && r.verdicts) || []) verdicts.set(v.number, v)
}))

// A sequence with nothing to wait on proceeds (the agent posted a conflict note).
// Sequencing two peers against each other would park both forever.
const preflightGo = (card) => {
  const v = verdicts.get(card.number)
  if (!v) return false
  if (v.verdict === 'proceed') return true
  return v.verdict === 'sequence' && (v.column === 'Ready' ||
    (!v.column && Array.isArray(v.blockedBy) && v.blockedBy.length === 0))
}
const preflightExit = (card) => {
  const v = verdicts.get(card.number) ||
    { verdict: 'skipped', detail: 'pre-flight returned no verdict; not built unchecked, retried next wave' }
  return {
    lane: 'preflight',
    status: v.verdict === 'skipped' ? 'failed' : 'blocked',
    column: v.column || (v.verdict === 'skipped' ? 'Ready' : 'Blocked'),
    detail: `${v.verdict}: ${v.detail}`,
  }
}

const results = await pipeline(
  input.cards,
  // Stage 1: classify cards entering at Ready; the label wins, the agent only adds one when missing.
  async (card) => {
    if (card.status !== 'Ready') return { card, cls: null }
    const typed = ['qa', 'bug', 'feature'].find((l) => labelsOf(card).includes(l))
    const cls = await agent(
      `Read GitHub issue #${card.number} ("${card.title}"): body and all comments (gh issue view ${card.number} --comments). ` +
      `Classify it: kind (feature | bug | qa) and complexity (low | medium | high), judged by the scope of change needed. ` +
      (typed
        ? `Its label says "${typed}": return kind "${typed}". The label routes the card; never override it.`
        : `It has no type label. Return feature or bug, never qa (only a person sets qa), and add that label: gh issue edit ${card.number} --add-label <kind>.`),
      { label: `classify:#${card.number}`, phase: 'Classify', model: classifyModel, schema: CLASSIFY_SCHEMA },
    )
    return { card, cls }
  },
  // Stage 2: the lane chain, entered at the card's current column.
  async (prev, card) => {
    const history = []
    const model = tierFor(prev && prev.cls)
    let at = card.status
    if (at === 'Ready' && readyLane(card) === 'build') {
      if (!preflightGo(card)) {
        history.push(preflightExit(card))
        return { number: card.number, history }
      }
      const b = await runLane('build', card, model, history)
      if (b.status !== 'advanced') return { number: card.number, history }
      at = 'QA'
    }
    if (at === 'Ready' && readyLane(card) === 'qa') at = 'QA'
    if (at === 'QA') {
      const q = await runLane('qa', card, model, history)
      if (q.status !== 'advanced') return { number: card.number, history }
      at = 'Review'
    }
    if (at === 'Review') {
      // Review always runs on the session model: it is the last check before a person.
      await runLane('review', card, undefined, history)
    }
    return { number: card.number, history }
  },
)

const summary = results.filter(Boolean).map((r) => {
  const last = r.history[r.history.length - 1] || { lane: 'none', status: 'failed', column: 'unknown', detail: 'no lane ran' }
  return {
    number: r.number,
    finalStatus: last.status,
    lastLane: last.lane,
    column: last.column,
    detail: last.detail,
    prUrl: last.prUrl || null,
    lanesRun: r.history.map((h) => `${h.lane}:${h.status}`).join(' → ') || 'none',
  }
})
log(`wave complete: ${summary.length} cards: ` + summary.map((s) => `#${s.number}=${s.finalStatus}@${s.column}`).join(', '))
return { cards: summary }
