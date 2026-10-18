import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

const source = (await readFile(new URL('../plugins/factory/workflows/factory-deliverable.js', import.meta.url), 'utf8'))
  .replace('export const meta =', 'const meta =')
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor
const execute = new AsyncFunction('args', 'agent', 'parallel', 'log', 'phase', source)
const sha = (c) => c.repeat(40)
const revision = { headSha: sha('a'), baseSha: sha('b'), mergeBaseSha: sha('c'), remoteHeadSha: '' }
const planDigest = 'd'.repeat(64), executionDigest = 'e'.repeat(64)
const authority = { basis: 'plan', reference: 'Approved implementation specification' }
const checkpoint = (patch = {}) => ({ version: 2, id: 'demo', stage: 'build', status: 'active',
  planDigest, approvalDigest: planDigest, executionDigest, approvalExecutionDigest: executionDigest,
  revision, worktree: '/repo/worktree', branch: 'feature/demo', preparerId: 'builder-1', authority,
  criteria: [{ id: 'ac1', description: 'Expected result' }], checks: {}, ...patch })
const report = (patch = {}) => ({ purpose: 'review:independent', stage: 'build', status: 'complete',
  planDigest, executionDigest, revision, reviewerId: 'reviewer-1', authority,
  coverage: { spec: 'ac1 verified in src/result:12', correctness: 'Connected callers and error paths inspected',
    tests: 'Regression detects the defect' }, findings: [], ...patch })

async function run({ state = checkpoint(), result = report(), rawArgs } = {}) {
  const calls = []
  const args = rawArgs ?? { repo: '/repo', deliverableId: 'demo', stage: state.stage, checkpoint: state }
  const agent = async (prompt, opts) => { calls.push({ prompt, ...opts }); return result }
  const parallel = (tasks) => Promise.all(tasks.map((fn) => fn()))
  const value = await execute(args, agent, parallel, () => {}, () => {})
  return { ...value, calls }
}

test('Build obtains one independent ponytail review, without duplicate axes or automation', async () => {
  const r = await run()
  assert.equal(r.calls.length, 1)
  assert.equal(r.calls[0].label, 'review:independent')
  assert.match(r.calls[0].prompt, /engineering:ponytail-review/)
  assert.match(r.calls[0].prompt, /Read-only/)
  assert.match(r.calls[0].prompt, /Never read prepared-review.md/)
  assert.doesNotMatch(r.calls[0].prompt, /Control data:|Finalize data:|Code-grounder|Historian/)
  assert.equal(r.calls[0].model, undefined)
  assert.equal(r.reports.length, 1)
  assert.deepEqual(r.reports[0], report())
  assert.equal(r.stage, 'build')
  assert.equal(Object.hasOwn(r, 'decision'), false)
})

test('Optional QA receives the same independent review after test changes', async () => {
  const state = checkpoint({ stage: 'qa', authority: { basis: 'agreed-scope', reference: 'Test improvement only' } })
  const proof = report({ stage: 'qa', authority: state.authority })
  const r = await run({ state, result: proof })
  assert.equal(r.calls.length, 1)
  assert.equal(r.stage, 'qa')
  assert.deepEqual(r.reports, [proof])
})

test('missing or malformed actual checker results are not synthesized into a pass', async () => {
  for (const result of [null, {}, report({ status: 'insufficient_data' }), report({ planDigest: 'f'.repeat(64) }),
    report({ reviewerId: 'builder-1' }), report({ findings: [{ category: 'Human', detail: 'Scope unresolved', blocking: true }] })]) {
    const r = await run({ result })
    assert.deepEqual(r.reports, [result])
    assert.equal(Object.hasOwn(r, 'decision'), false)
    assert.equal(r.calls.length, 1)
  }
})

test('root cannot select arbitrary public activity, legacy or incomplete checkpoint for review', async () => {
  for (const state of [checkpoint({ version: 1 }), checkpoint({ stage: 'publish' }),
    checkpoint({ status: 'ready' }), checkpoint({ stopRequested: true }), checkpoint({ preparerId: '' }),
    checkpoint({ approvalExecutionDigest: 'f'.repeat(64) }), checkpoint({ approvalDigest: 'f'.repeat(64) }),
    checkpoint({ revision: null }), checkpoint({ authority: null })]) {
    await assert.rejects(run({ state }), /invalid|needs/i)
  }
  await assert.rejects(run({ rawArgs: { repo: '/repo', deliverableId: '../escape', stage: 'build', checkpoint: checkpoint() } }), /invalid|needs/i)
})

test('full forty- and sixty-four-character Git identities are supported without prefixes', async () => {
  const pin = { headSha: 'a'.repeat(64), baseSha: 'b'.repeat(64), mergeBaseSha: 'c'.repeat(64), remoteHeadSha: null }
  const r = await run({ state: checkpoint({ revision: pin }), result: report({ revision: pin }) })
  assert.deepEqual(r.revision, pin)
  await assert.rejects(run({ state: checkpoint({ revision: { ...pin, headSha: 'abcdef' } }) }), /invalid|needs/i)
})
