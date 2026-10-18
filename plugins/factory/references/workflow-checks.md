# One independent review, optional workflow adapter

Root owns CLI claim/begin/start/pin/baseline/acceptance/conclude/release and publication.
Workers never own lifecycle or provider mutations. Read references/reviewer-role.md.

Direct Agent is sufficient for the single independent reviewer inside Build or QA.
`workflows/factory-deliverable.js` is an optional adapter for that same reviewer, not an
additional mandatory check or pipeline. Input is {repo,deliverableId,stage,checkpoint:<full
validated v2 state>}, stage build or qa. Output is {stage,planDigest,revision,reports:[report]}.
It launches no preparer, nested reviewers, state-control or publisher agents.

Root first runs the separate Builder/test-improver, pins the clean revision, executes actual
approved commands through baseline and records criterion evidence. A worker's test narrative
is not runner proof. Missing manual/browser/live evidence remains pending. Supply explicit
approved spec/authority and current full revision; the reviewer reads connected code and
invokes engineering:ponytail-review once, covering spec, correctness and tests distinctly.
No routine Standards/Spec fanout, QA audit or truth-role chain.

The report binds planDigest, executionDigest, revision, selected stage and purpose
review:independent. reviewerId is a unique assigned reviewer context identifier distinct from preparerId;
root verifies actual separate Agent launches, recording runtime provenance when available;
authority copies state.authority exactly. coverage requires nonempty spec, correctness and
tests assessments. status complete means review finished, not a pass regardless of findings;
missing evidence is insufficient_data. Findings carry category/detail/blocking; concrete
witnesses belong in detail. Do not substitute confidence scores for evidence.

Root submits the full report to conclude. Deterministic engine composes the real runner,
required criterion proofs and independent report. It stays on the selected activity and
recommends a next action, never automatically begins another command. Code/test changes
invalidate final review: repin, rerun actual commands/affected evidence and obtain a fresh
independent review. At most two in-scope remediation rounds across resume; human/scope/
product/dependency gates stop immediately. No extra retry debit or automatic publication.
