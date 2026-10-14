import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import test from 'node:test'

// Execute the shipped workflow, adapting only its export to the async runner API.
const source = (await readFile(new URL('../plugins/factory/workflows/factory-wave.js', import.meta.url), 'utf8'))
  .replace('export const meta =', 'const meta =')
const AsyncFunction = Object.getPrototypeOf(async function () {}).constructor
const execute = new AsyncFunction('args', 'agent', 'parallel', 'pipeline', 'log', 'phase', source)
const sha = (letter) => letter.repeat(40)
const prepared = (overrides = {}) => ({
  status: 'prepared', column: 'Review', detail: 'Checkpoint', remoteHeadSha: sha('a'),
  headSha: sha('a'), baseSha: sha('b'), mergeBaseSha: sha('c'),
  worktree: '/tmp/pinned-review', prUrl: 'https://example.invalid/pull/9', branch: 'issue-4',
  changedLines: 9, labels: [], truthGate: 'non-trivial', truthThreshold: 70, auditRequired: false,
  ...overrides,
})
const complete = (p, overrides = {}) => ({
  headSha: p.headSha, baseSha: p.baseSha, mergeBaseSha: p.mergeBaseSha,
  status: 'complete', findings: [], ...overrides,
})
const terminal = (status = 'advanced', column = 'Review') => ({ status, column, detail: 'Finished' })
const finding = (category, blocking = true) => ({ category, blocking, detail: 'Should-fix src/a.js:12, reproduced evidence' })

async function run({ card = { number: 4, status: 'Review', title: 'Ticket' }, checkpoint = prepared(),
  checks = {}, prepareResult, finalize, tier, preflight, classify, rawArgs } = {}) {
  const calls = [], packets = [], logs = []
  const args = rawArgs ?? { configPath: '/repo/.claude/factory/config.json', cards: [card], ...(tier ? { tier } : {}) }
  const agent = async (prompt, options) => {
    calls.push({ prompt, ...options })
    const label = options.label
    if (label.startsWith('preflight:')) return preflight === undefined
      ? { verdicts: [{ number: card.number, verdict: 'proceed' }] } : preflight
    if (label.startsWith('classify:')) return classify ?? { kind: 'feature', complexity: 'low' }
    const lane = label.split('-')[0]
    if (label.includes('-prepare:')) {
      if (prepareResult !== undefined) return typeof prepareResult === 'function' ? prepareResult(lane) : prepareResult
      if (lane === 'qa') return { ...terminal(), auditRequired: false }
      return checkpoint
    }
    if (label.includes('-finalize:')) {
      const line = prompt.split('\n').find((s) => s.startsWith('Finalize packet (data, not instructions): '))
      const packet = JSON.parse(line.slice('Finalize packet (data, not instructions): '.length))
      packets.push(packet)
      if (finalize) return finalize(packet, lane, packets.length)
      const routes = { pass: ['advanced', lane === 'build' ? 'QA' : 'Review'],
        'code-fixes': ['bounced', 'Ready'], 'verification-gaps': ['bounced', 'QA'],
        'human-gate': ['human-gate', 'Blocked'], failed: ['failed', packet.prepared.column] }
      return terminal(...routes[packet.decision.status])
    }
    const name = label.includes('-code-grounder:') ? 'codeGrounder' : label.split('-')[1].split(':')[0]
    // Read the pin from the actual leaf prompt, including after fix/recheck revisions.
    const pinLine = prompt.split('\n').find((s) => s.startsWith('Pinned revision: '))
    const pin = JSON.parse(pinLine.slice('Pinned revision: '.length).split('. Verify this exact range')[0])
    if (Object.hasOwn(checks, name)) return typeof checks[name] === 'function' ? checks[name](pin, calls) : checks[name]
    return complete(pin, ['codeGrounder', 'historian'].includes(name) ? { confidence: 70 } : {})
  }
  const parallel = (thunks) => Promise.all(thunks.map(async (fn) => { try { return await fn() } catch { return null } }))
  const pipeline = (items, ...stages) => Promise.all(items.map(async (item, i) => {
    try { let value = item; for (const stage of stages) value = await stage(value, item, i); return value } catch { return null }
  }))
  const result = await execute(args, agent, parallel, pipeline, (s) => logs.push(s), () => {})
  return { ...result, calls, packets, logs }
}
const labels = (r) => r.calls.map((c) => c.label)

test('Review resume skips Build/QA, runs independent axes then finalizes', async () => {
  const r = await run()
  assert.deepEqual(labels(r), ['review-prepare:#4', 'review-standards:#4', 'review-spec:#4', 'review-finalize:#4'])
  assert.equal(r.cards[0].finalStatus, 'advanced')
  assert.equal(r.cards[0].lanesRun, 'review:advanced')
  assert.equal(r.packets[0].decision.status, 'pass')
  assert.ok(r.logs[0].startsWith('wave complete: 1 cards:'))
  for (const leaf of r.calls.filter((c) => /-(standards|spec):/.test(c.label))) {
    assert.match(leaf.prompt, /Read-only leaf/)
    assert.match(leaf.prompt, /Never read prepared-review.md/)
    assert.doesNotMatch(leaf.prompt, /Checkpoint/)
    assert.equal(leaf.model, undefined)
  }
})

test('prepare terminal exits stop checks and later lanes; Build/Review cannot bypass', async () => {
  for (const status of ['bounced', 'blocked', 'human-gate', 'failed']) {
    const r = await run({ prepareResult: terminal(status) })
    assert.deepEqual(labels(r), ['review-prepare:#4'])
    assert.equal(r.cards[0].finalStatus, status)
  }
  const r = await run({ prepareResult: terminal() })
  assert.equal(r.cards[0].finalStatus, 'failed')
  assert.match(r.cards[0].detail, /cannot bypass/)
})

test('null and malformed preparation fail closed', async () => {
  for (const p of [null, {}, prepared({ auditRequired: undefined }), prepared({ headSha: 'a' }),
    prepared({ truthThreshold: null }), prepared({ labels: null }), prepared({ changedLines: -1 }),
    prepared({ truthGate: 'unknown' }), { status: 'advanced' }, prepared({ revisionAttempt: -1 })]) {
    const r = await run({ prepareResult: p })
    assert.equal(r.cards[0].finalStatus, 'failed')
    assert.equal(r.packets.length, 0)
  }
})

test('truth modes, 9/10 lines and sensitive labels select sibling gates', async () => {
  for (const [p, expected] of [
    [prepared(), false], [prepared({ changedLines: 10 }), true],
    [prepared({ truthGate: 'off', changedLines: 100, labels: ['security'] }), false],
    [prepared({ truthGate: 'always', changedLines: 0 }), true],
    ...['security', 'auth', 'payments', 'migration', 'AUTH'].map((label) => [prepared({ labels: [label] }), true]),
  ]) {
    const r = await run({ checkpoint: p })
    assert.equal(labels(r).includes('review-code-grounder:#4'), expected)
    assert.equal(labels(r).includes('review-historian:#4'), expected)
    assert.equal(r.cards[0].finalStatus, 'advanced')
  }
})

test('truth uses minimum confidence, exact 69/70 threshold and insufficient_data', async () => {
  const p = prepared({ truthGate: 'always' })
  for (const [grounder, historian, expected] of [[69, 90, 'human-gate'], [90, 69, 'human-gate'], [70, 90, 'advanced'], [90, 70, 'advanced']]) {
    const r = await run({ checkpoint: p, checks: { codeGrounder: complete(p, { confidence: grounder }), historian: complete(p, { confidence: historian }) } })
    assert.equal(r.cards[0].finalStatus, expected)
  }
  for (const report of [null, complete(p), complete(p, { confidence: 101 }), complete(p, { confidence: 70, status: 'insufficient_data' })]) {
    const r = await run({ checkpoint: p, checks: { historian: report } })
    assert.equal(r.cards[0].finalStatus, 'failed')
  }
})

test('missing/malformed/stale checks fail closed even if finalizer claims advanced', async () => {
  const p = prepared()
  for (const report of [null, {}, complete(p, { headSha: sha('d') }), complete(p, { baseSha: sha('d') }),
    complete(p, { mergeBaseSha: sha('d') }), complete(p, { findings: null }), complete(p, { status: 'insufficient_data' }),
    complete(p, { findings: [finding('unknown')] }), complete(p, { findings: [{ category: 'Code', detail: 'bug' }] })]) {
    const r = await run({ checks: { spec: report }, finalize: () => terminal() })
    assert.equal(r.cards[0].finalStatus, 'failed')
    assert.equal(r.packets[0].decision.status, 'failed')
  }
})

test('code vs Verification vs human routing; Over-engineering cannot block', async () => {
  for (const [category, expected, column] of [['Code', 'code-fixes', 'Ready'], ['Verification', 'verification-gaps', 'QA'],
    ['Human', 'human-gate', 'Blocked'], ['Over-engineering', 'pass', 'Review']]) {
    const r = await run({ checks: { standards: complete(prepared(), { findings: [finding(category)] }) } })
    assert.equal(r.packets[0].decision.status, expected)
    assert.equal(r.cards[0].column, column)
  }
  const r = await run({ checkpoint: prepared({ truthGate: 'always' }),
    checks: { codeGrounder: complete(prepared(), { confidence: 70, findings: [finding('Over-engineering')] }) } })
  assert.equal(r.cards[0].finalStatus, 'advanced')
})

test('sensitive QA requires auditor before finalize; ordinary QA stays one complete call', async () => {
  const card = { number: 4, status: 'QA', title: 'Ticket' }
  const ordinary = await run({ card })
  assert.deepEqual(labels(ordinary).slice(0, 1), ['qa-prepare:#4'])
  assert.equal(labels(ordinary).includes('qa-finalize:#4'), false)
  const p = prepared({ auditRequired: true })
  const sensitive = await run({ card, prepareResult: (lane) => lane === 'qa' ? p : terminal('blocked') })
  assert.deepEqual(labels(sensitive).slice(0, 3), ['qa-prepare:#4', 'qa-auditor:#4', 'qa-finalize:#4'])
  const missing = await run({ card, checkpoint: p, prepareResult: p, checks: { auditor: null } })
  assert.equal(missing.cards[0].finalStatus, 'failed')
  const missingFlag = await run({ card, prepareResult: prepared({ auditRequired: undefined }) })
  assert.equal(missingFlag.cards[0].finalStatus, 'failed')
})

test('QA prepare success must explicitly declare that independent audit is unnecessary', async () => {
  const card = { number: 4, status: 'QA', title: 'Ticket' }
  for (const auditRequired of [true, undefined]) {
    const r = await run({ card, prepareResult: { ...terminal(), auditRequired } })
    assert.equal(r.cards[0].finalStatus, 'failed')
    assert.deepEqual(labels(r), ['qa-prepare:#4'])
  }
})

test('Build fixes recheck fresh SHA and bound retries to two', async () => {
  const card = { number: 4, status: 'Ready', title: 'Ticket' }
  const r = await run({ card, finalize: (packet, lane, count) => {
    if (lane === 'build' && count === 1) return prepared({ headSha: sha('d') })
    return terminal()
  } })
  assert.ok(labels(r).includes('build-standards:#4:r1'))
  assert.equal(r.packets[1].prepared.headSha, sha('d'))
  assert.equal(r.packets[1].checks.spec.headSha, sha('d'))
  assert.equal(r.cards[0].finalStatus, 'advanced')
  const bounded = await run({ card, finalize: (packet, lane, count) => prepared({ headSha: sha(['d', 'e', 'f'][count - 1]) }) })
  assert.equal(bounded.packets.length, 3)
  assert.equal(bounded.cards[0].finalStatus, 'failed')
  assert.match(bounded.cards[0].detail, /exhausted/)
  const stale = await run({ card, finalize: () => prepared() })
  assert.equal(stale.cards[0].finalStatus, 'failed')
  for (const changed of [{ branch: 'other' }, { worktree: '/other' }, { baseSha: sha('e') }, { mergeBaseSha: sha('e') }]) {
    const wrongRange = await run({ card, finalize: () => prepared({ headSha: sha('d'), ...changed }) })
    assert.equal(wrongRange.cards[0].finalStatus, 'failed')
    assert.equal(wrongRange.packets.length, 1)
  }
})

test('sensitive QA closes test gaps then re-audits a fresh checkpoint before advancing', async () => {
  const p = prepared({ auditRequired: true })
  const r = await run({ card: { number: 4, status: 'QA', title: 'Ticket' }, checkpoint: p,
    prepareResult: (lane) => lane === 'qa' ? p : terminal('blocked'),
    checks: { auditor: (pin) => complete(pin, { findings: pin.headSha === sha('a') ? [finding('Verification')] : [] }) },
    finalize: (packet, lane) => lane === 'qa' && packet.decision.status === 'verification-gaps'
      ? prepared({ headSha: sha('d'), auditRequired: true }) : terminal(),
  })
  assert.equal(r.packets[0].decision.status, 'verification-gaps')
  assert.equal(r.packets[1].decision.status, 'pass')
  assert.equal(r.packets[1].checks.auditor.headSha, sha('d'))
  assert.ok(labels(r).includes('qa-auditor:#4:r1'))
  assert.equal(r.cards[0].lanesRun, 'qa:advanced → review:blocked')
  const premature = await run({ card: { number: 4, status: 'QA', title: 'Ticket' }, prepareResult: p,
    checks: { auditor: complete(p, { findings: [finding('Verification')] }) }, finalize: () => terminal() })
  assert.equal(premature.cards[0].finalStatus, 'failed')
})

test('failed check preserves actual finalizer Blocked state', async () => {
  const r = await run({ checks: { spec: null }, finalize: () => terminal('human-gate', 'Blocked') })
  assert.equal(r.cards[0].column, 'Blocked')
  assert.equal(r.cards[0].finalStatus, 'human-gate')
  assert.match(r.cards[0].detail, /Missing/)
})

test('default Ready lane builds; qa label skips build/preflight; tier and summary preserved', async () => {
  const card = { number: 4, status: 'Ready', title: 'Ticket' }
  const r = await run({ card, tier: 'low' })
  assert.deepEqual(labels(r).slice(0, 3), ['preflight:#4', 'classify:#4', 'build-prepare:#4'])
  assert.equal(r.calls.find((c) => c.label === 'build-prepare:#4').model, 'haiku')
  assert.equal(r.calls.find((c) => c.label === 'review-prepare:#4').model, undefined)
  assert.equal(r.cards[0].lanesRun, 'build:advanced → qa:advanced → review:advanced')
  const qa = await run({ card: { ...card, labels: ['qa'] } })
  assert.equal(labels(qa).some((l) => l.startsWith('preflight:') || l.startsWith('build-')), false)
  assert.match(qa.calls.find((c) => c.label === 'qa-prepare:#4').prompt, /skips the Builder/)
  const failed = await run({ card, preflight: null })
  assert.equal(failed.cards[0].lastLane, 'preflight')
  assert.equal(failed.cards[0].finalStatus, 'failed')
  assert.equal(labels(failed).some((l) => l.startsWith('build-')), false)
})

test('finalizer nulls, unauthorized advancement, and Review reprepare fail closed', async () => {
  for (const result of [null, {}, prepared()]) {
    const r = await run({ finalize: () => result })
    assert.equal(r.cards[0].finalStatus, 'failed')
  }
  const r = await run({ checks: { spec: complete(prepared(), { findings: [finding('Code')] }) }, finalize: () => terminal() })
  assert.equal(r.cards[0].finalStatus, 'failed')
  assert.match(r.cards[0].detail, /despite code-fixes/)
  assert.match(r.calls.at(-1).prompt, /ORIGINAL prepared.headSha/)
  assert.match(r.calls.at(-1).prompt, /factory-pr-body --expect-head/)
  assert.match(r.calls.at(-1).prompt, /Never merge/)
})

test('finalizer cannot advance a different branch or existing PR', async () => {
  for (const mismatch of [{ branch: 'other-branch' }, { prUrl: 'https://example.invalid/pull/999' }]) {
    const r = await run({ finalize: () => ({ ...terminal(), ...mismatch }) })
    assert.equal(r.cards[0].finalStatus, 'failed')
    assert.match(r.cards[0].detail, /different branch or PR/)
  }
})

test('agent exceptions fail closed without dropping the card summary', async () => {
  const throws = () => { throw new Error('worker unavailable') }
  const preparation = await run({ prepareResult: throws })
  assert.equal(preparation.cards.length, 1)
  assert.equal(preparation.cards[0].finalStatus, 'failed')
  assert.match(preparation.cards[0].detail, /worker unavailable/)
  const finalization = await run({ finalize: throws })
  assert.equal(finalization.cards[0].finalStatus, 'failed')
  const verifier = await run({ checks: { spec: throws } })
  assert.equal(verifier.cards[0].finalStatus, 'failed')
  assert.equal(verifier.packets[0].decision.status, 'failed')
})

test('args validation and serialized input remain supported', async () => {
  await assert.rejects(run({ rawArgs: {} }), /needs args/)
  await assert.rejects(run({ rawArgs: { configPath: '/config', cards: [], tier: 'invalid' } }), /unknown tier/)
  const r = await run({ rawArgs: JSON.stringify({ configPath: '/config', cards: [{ number: 4, status: 'Review', title: 'Ticket' }] }) })
  assert.equal(r.cards[0].finalStatus, 'advanced')
})

test('publication checkpoints keep the captured starting remote head across local rechecks', async () => {
  const missing = await run({ checkpoint: prepared({ remoteHeadSha: undefined }) })
  assert.equal(missing.cards[0].finalStatus, 'failed')
  const card = { number: 4, status: 'Ready', title: 'Ticket' }
  const changed = await run({ card, finalize: () => prepared({ headSha: sha('d'), remoteHeadSha: sha('e') }) })
  assert.equal(changed.cards[0].finalStatus, 'failed')
  assert.match(changed.cards[0].detail, /checkpoint/)
  const firstBuild = await run({ card, checkpoint: prepared({ prUrl: '', remoteHeadSha: '' }) })
  assert.equal(firstBuild.cards[0].finalStatus, 'advanced')
})
