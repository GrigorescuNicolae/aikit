# Shared manual command contract

Six public commands are user-only. Only an explicit invocation selects an activity;
recommendations never authorize another command. Plan does not launch Build, Build/QA do
not launch Publish, standalone Review does not advance state. There is no factory-auto.
The sole internal chain is Build/QA preparation, runner, independent review and bounded
in-scope remediation. QA is optional; do not run it as a mandatory pipeline stage.

## Authority and state

The interactive root asks questions and owns deterministic CLI mutations through Bash.
Consult `bin/factory --help` and command help; use returned state/schema, not invented flags
or ad hoc state JSON edits. Read `skills/factory/references/config.md` for payloads.
One writer per deliverable: claim a session owner, consume every returned generation and
release in finally after reloading state, including failure. An abandoned owner can be
released only after explicit takeover and verifying its runner has stopped. Never bypass a
permission refusal, broaden harness permissions or ask a worker to perform a denied action.

State v2 separates selected command from outcome/evidence. Legacy v1 is read-only for
status/history; `done` stays terminal. Incomplete legacy work requires explicit adoption,
reconciliation of uncertain external operations and a newly approved manual contract.
Preserve code/history/external identities; revoke old evidence/approval rather than
reinterpret it. No legacy automatic execution or implicit migration.

Build needs an approved spec, technical approach, criteria, exact execution commands and
publication policy. QA can use an approved small behavior-preserving scope instead of a
full Plan interview. Live access, destructive operations, new scope/policy/dependencies and
product decisions require human approval. Worker findings and engineering skills do not
grant that authority. Build authorizes scoped implementation, tests, local commits and
internal independent review; it does not authorize push/PR. Standalone Review is read-only.

## Evidence identity

Bind runner, criterion evidence and final review to the approved planDigest,
executionDigest and exact full head/base/merge-base revision. Only CLI pin computes revision;
never manufacture runner evidence from worker claims. Code/test changes invalidate final
review and affected proofs; rerun approved commands and review the new revision. Missing
manual/browser/live evidence required by the approved criteria remains pending and blocks
completion/publication even when automated tests and technical review pass.
Changed criteria, commands or policy require reapproval and affected verification; editorial
notes outside the approved contract do not require another planning ceremony.

On resume reconcile actual dirty/unpinned work, requirement and assigned identity before
continuing the explicitly selected activity. Preserve edits, budgets and uncertain outcomes;
no WIP commit is required merely to inspect recovery. Never reset work to make it look green.
Crash or blocked preparation is incomplete, unreviewed implementation, not successful Build.
Stop means no later launches, not promised rollback/cancellation of an in-flight operation.

## Minimal ending

Every command ends with four short parts:

- **Result:** bounded outcome and exact target or deliverable.
- **Evidence:** real commands/results, revision and criterion/review proof; distinguish skipped.
- **Blockers:** pending evidence, unknowns or decisions, or none.
- **Next:** ONE recommended next action and why. Never execute the recommendation.

Use `references/block-template.md` for a detailed human gate. Keep internal evidence local;
`references/writing-standard.md` applies to public prose. No boards, tracker status/control
labels, automatic merge or unrelated work. No live smoke tests, installation, login or
plugin updates without separate approval.
