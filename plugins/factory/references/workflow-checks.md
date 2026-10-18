# Independent stage checks

The root owns lifecycle operations through direct Bash CLI calls. The checks-only
`workflows/factory-deliverable.js` takes `{repo,deliverableId,stage,checkpoint:<full state>,tier?}`
and returns `{stage,planDigest,revision,reports:[<full independent reports>]}`. It never
claims, starts, pins, advances, releases, runs baseline or publishes. No control agents,
finalize-at-pass agents, publisher or redundant Review preparation.

## Preparation and identity

Root launches Build/QA preparation through Agent, then calls `pin`; no Review preparer.
The CLI computes full Git head/base/merge-base SHAs and preserves initial remote head
separately. A clean registered worktree and approved plan/execution are required for a
checkpoint. Preparation can recover preserved dirty work; uncommitted changes cannot be
verified. Workers cannot self-certify independent purposes or alter lifecycle state.

Store reports and full workflow bundles under the primary checkout's ignored
`.claude/factory/deliverables/<id>/`. Bind each report to stage, purpose, exact approved
plan digest and full revision. Include status, criterion/witness findings and stable prior
finding IDs. Keep preparer hypotheses and sibling findings private until each checker has
formed its own conclusions from criteria and raw code/history.

## Required evidence

| Stage | Independent workflow checks | Other evidence |
|---|---|---|
| Build | Standards and Spec separately | Build preparation |
| QA | Test-gap auditor when risk requires | CLI runner baseline plus separate manual/UI evidence |
| Review | Standards and Spec separately; Code-grounder and Historian when risk requires | Prior criterion proofs and finding history |

Unknown/non-trivial/sensitive effects take the conservative audit/truth path. Risk follows
effects and verification gaps, never labels or line count. Reuse accepted reports only at
exact plan/revision/stage/purpose identity; final-review independence remains required.

Findings carry Human, Code, Verification or Over-engineering category, severity, criterion
and file:line/witness evidence. Truth checks include numeric confidence 0–100; both must
meet 70. Over-engineering alone is nonblocking Should fix and cannot reduce confidence.
Missing/unverifiable confidence or unavailable evidence is insufficient data.

QA baseline is produced only by `baseline ID` from approved structured execution commands,
without shell interpolation. The runner persists stdout/stderr paths, exit codes, duration
and plan/execution/revision identity. Agent-declared exit codes are not baseline evidence.
Timeout, nonzero, interruption, stop or revision/worktree drift cannot pass. Empty commands
do not imply green. This version requires meaningful executable verification; a purely
manual baseline is unsupported. Non-scriptable criteria need separate proof, never a
fictional automated baseline. A tracked output change needs a
new checkpoint and rerun. Automated commands cannot claim browser/manual/live coverage.

## Conclude and route

Root submits the full workflow output to CLI `conclude`. The store validates the entire
bundle before atomically persisting reports and decision; QA baseline is composed from
state. No LLM pass override, partial bundle acceptance or self-review substitution.

Follow persisted `conclude.decision.outcome`: `pass` advances mechanically, `blocked`
returns to the human, `remediate` routes findings to the appropriate preparation worker.
Human > Code > Verification: Code goes to Build; Verification originating in Build stays
Build, all other Verification goes to QA. Insufficient data/confidence blocks for evidence
without automatically spending code-remediation budget. Each remediation debits its
originating stage, at most two across resume; reviewers never fix their own findings.

Any code/test/evidence commit invalidates affected checks. Root pins and starts a fresh
stage workflow from current state, never cached replay. Only root's guarded CLI publication
after all gates may push/create/update the final PR; workers remain read-only or local-only.
