import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

const source = (await readFile(new URL('../plugins/factory/workflows/factory-deliverable.js', import.meta.url), 'utf8'))
  .replace('export const meta =', 'const meta =')
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor
const execute = new AsyncFunction('args', 'agent', 'parallel', 'log', 'phase', source)
const sha = (c) => c.repeat(40)
const revision = { headSha: sha('a'), baseSha: sha('b'), mergeBaseSha: sha('c'), remoteHeadSha: '' }
const digest = 'd'.repeat(64)
const executionDigest = 'e'.repeat(64)
const low = { level: 'low', effects: ['documentation'], reasons: ['Only documentation'] }
const high = { level: 'high', effects: ['auth'], reasons: ['Authorization boundary'] }
const report = (purpose, overrides = {}) => ({ purpose, stage: purpose.split(':')[0], status: 'complete',
  planDigest: digest, revision, findings: [], ...(['review:codeGrounder', 'review:historian'].includes(purpose) ? { confidence: 70 } : {}), ...overrides })

async function run({ stage = 'build', risk = low, existing = {}, checks = {}, rawArgs } = {}) {
  const calls = []
  const checkpoint = { id: 'demo', stage, status: 'active', planDigest: digest, approvalDigest: digest, executionDigest, approvalExecutionDigest: executionDigest,
    revision, worktree: '/repo/.claude/factory/worktrees/demo', branch: 'factory/demo', risk, complexity: 'medium', checks: existing }
  const input = rawArgs ?? { repo: '/repo', deliverableId: 'demo', stage, checkpoint }
  const agent = async (prompt, opts) => {
    calls.push({ prompt, ...opts })
    const purpose = opts.label
    return Object.hasOwn(checks, purpose) ? checks[purpose] : report(purpose, { revision: input.checkpoint.revision })
  }
  const parallel = (tasks) => Promise.all(tasks.map(async (fn) => { try { return await fn() } catch { return null } }))
  const result = await execute(input, agent, parallel, () => {}, () => {})
  return { ...result, calls }
}

test('Build launches exactly two independent leaves and returns conclude payload', async () => {
  const r = await run()
  assert.deepEqual(r.calls.map((c) => c.label), ['build:standards', 'build:spec'])
  assert.equal(r.stage, 'build')
  assert.equal(r.planDigest, digest)
  assert.deepEqual(r.revision, revision)
  assert.deepEqual(r.reports.map((p) => p.purpose), ['build:standards', 'build:spec'])
  for (const c of r.calls) {
    assert.match(c.prompt, /Read-only/)
    assert.match(c.prompt, /Never read prepared-review.md/)
    assert.doesNotMatch(c.prompt, /Control data:|Finalize data:|control:|Mode: prepare/)
  }
})

test('Review has no preparator, finalizer, state-control or publisher agents', async () => {
  const r = await run({ stage: 'review', risk: high })
  assert.deepEqual(r.calls.map((c) => c.label), ['review:standards', 'review:spec', 'review:codeGrounder', 'review:historian'])
  assert.ok(r.calls.every((c) => c.model === undefined))
  assert.equal(r.reports.length, 4)
})

test('QA baseline is executed outside workflow; only risky QA launches an auditor', async () => {
  const ordinary = await run({ stage: 'qa' })
  assert.equal(ordinary.calls.length, 0)
  assert.deepEqual(ordinary.reports, [])
  for (const risk of [high, { level: 'unknown', reasons: ['Unknown effects'] }]) {
    const r = await run({ stage: 'qa', risk })
    assert.deepEqual(r.calls.map((c) => c.label), ['qa:auditor'])
  }
})

test('only complete exact-purpose/plan/revision reports are reused', async () => {
  for (const override of [{ status: 'insufficient_data' }, { stage: 'build' }, { purpose: 'build:standards' },
    { planDigest: 'e'.repeat(64) }, { revision: { ...revision, headSha: sha('f') } },
    { findings: [{ category: 'Code', detail: 'broken', blocking: 'yes' }] }]) {
    const r = await run({ stage: 'review', existing: { 'review:standards': report('review:standards', override) } })
    assert.ok(r.calls.some((c) => c.label === 'review:standards'))
  }
  const r = await run({ stage: 'review', existing: { 'review:standards': report('review:standards') } })
  assert.deepEqual(r.calls.map((c) => c.label), ['review:spec'])
  assert.equal(r.reports.length, 2)
})

test('missing/malformed checker outputs cannot become a clean pass', async () => {
  for (const value of [null, {}, report('review:spec', { status: 'insufficient_data' }),
    report('review:spec', { planDigest: 'e'.repeat(64) })]) {
    const r = await run({ stage: 'review', checks: { 'review:spec': value } })
    assert.equal(Object.hasOwn(r, 'decision'), false)
    assert.deepEqual(r.reports.find((p) => p?.purpose === 'review:spec') ?? null, value?.purpose ? value : null)
  }
})

test('truth confidence and blocking findings reach deterministic CLI unchanged', async () => {
  const truth = report('review:historian', { confidence: 69 })
  const spec = report('review:spec', { findings: [{ category: 'Human', detail: 'New scope', blocking: true }] })
  const r = await run({ stage: 'review', risk: high, checks: { 'review:historian': truth, 'review:spec': spec } })
  assert.deepEqual(r.reports.find((p) => p.purpose === truth.purpose), truth)
  assert.deepEqual(r.reports.find((p) => p.purpose === spec.purpose), spec)
  assert.equal(Object.hasOwn(r, 'status'), false)
})

test('unknown or misleading low effects cannot disable required checks', async () => {
  const r = await run({ stage: 'review', risk: { level: 'low', effects: ['auth'], reasons: ['Small diff'] } })
  assert.equal(r.calls.length, 4)
})

test('unapproved, stopped or mismatched stage inputs rejected before any agents', async () => {
  const base = { repo: '/repo', deliverableId: 'demo', stage: 'review', checkpoint: {
    id: 'demo', stage: 'review', status: 'active', planDigest: digest, approvalDigest: digest, executionDigest, approvalExecutionDigest: executionDigest,
    revision, worktree: '/repo/worktree', branch: 'factory/demo', risk: low, checks: {} } }
  for (const input of [{}, { ...base, stage: 'publish' }, { ...base, deliverableId: '../escape' },
    { ...base, checkpoint: { ...base.checkpoint, approvalDigest: 'e'.repeat(64) } },
    { ...base, checkpoint: { ...base.checkpoint, approvalExecutionDigest: 'f'.repeat(64) } },
    { ...base, checkpoint: { ...base.checkpoint, stopRequested: true } },
    { ...base, checkpoint: { ...base.checkpoint, stage: 'build' } }]) {
    await assert.rejects(run({ rawArgs: input }), /invalid|needs/i)
  }
})

test('full SHA-256 Git object IDs use the same identity contract as Python', async () => {
  const pin64 = { ...revision, headSha: 'a'.repeat(64), baseSha: 'b'.repeat(64), mergeBaseSha: 'c'.repeat(64) }
  const r = await run({ rawArgs: { repo: '/repo', deliverableId: 'demo', stage: 'build', checkpoint: {
    id: 'demo', stage: 'build', status: 'active', planDigest: digest, approvalDigest: digest, executionDigest, approvalExecutionDigest: executionDigest, revision: pin64,
    branch: 'factory/demo', worktree: '/repo/worktree', risk: low, checks: {} } } })
  assert.deepEqual(r.revision, pin64)
})
