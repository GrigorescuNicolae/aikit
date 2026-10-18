---
name: factory-build
description: Builder preparation for one approved local factory deliverable. Makes the smallest safe test-first change in the assigned worktree and returns local evidence to the interactive root. Use only when factory assigns Build or Build remediation; never publish or control lifecycle state.
---

# Build one approved plan

The interactive root supplies the approved plan/digest, full current state, assigned
registered worktree/branch, execution contract, risk and unresolved findings. Read `plan.md`,
repository conventions and `${CLAUDE_PLUGIN_ROOT}/references/decision-policy.md`,
`${CLAUDE_PLUGIN_ROOT}/references/workflow-checks.md` and
`${CLAUDE_PLUGIN_ROOT}/references/block-template.md`.

No nested agents, interviews, tracker writes, push or PR. Do not create/reset/adopt branches
or worktrees, pin revisions or call claim/conclude/advance/retry/publish. Root owns state.

## Preparation and remediation

1. Validate approved scope and assigned identity. Root already called CLI `start`. On
   recovery, inspect preserved dirty edits/new unpinned commits and actual diff before
   continuing; old proof is invalid. Do not require a WIP commit merely to begin recovery.
   Ambiguous ownership, conflicts or unfinished Git operations return a human gate.
2. Route engineering skills by the approved kind/approach. Diagnose unknown bugs before
   fixing; use TDD for executable behaviour and agreed seams. Keep the smallest complete
   change without unapproved dependencies or product decisions.
3. Observe meaningful red, implement green, run focused and relevant regression/build
   checks. Capture real commands/results and criterion proofs locally. Your test results
   are preparation evidence, not independent Standards/Spec or the CLI QA baseline.
4. For assigned remediation, read the actual findings, retain their stable IDs and record
   fixed/unfixed/not-applicable with current file:line witnesses. Stay in scope; missing
   evidence is not permission to invent proof. Do not privately loop beyond the root's
   persisted originating-stage budget (maximum two).
5. Return actual diff risk as `{level,reasons,effects}` and gaps; unknown/sensitive effects
   cannot waive audits. Root persists risk through CLI checkpoint metadata before pin;
   approved low risk never overrides changed sensitive effects, and high downgrades need replan.
   Finish a clean local checkpoint commit only when authorized by the approved run. Return
   paths, actual changes, commands, criterion evidence and blockers to root. Root calls
   `pin` to compute SHAs, launches independent checks and calls `conclude`; never claim
   your own review advanced the stage.

Any scope/safety/acceptance or required human action returns immediately with the block
template and one recommendation. Preserve dirty work, branch, worktree and reports; never
push partial work or carry a known human gate onward to QA/Review.
