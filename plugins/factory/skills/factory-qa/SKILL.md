---
name: factory-qa
description: QA preparation for one approved local factory deliverable. Maps acceptance proof, closes test gaps red-first and collects non-scriptable evidence for the interactive root. Use only when factory assigns QA or QA remediation; never publish or manufacture runner baseline evidence.
---

# QA one approved plan

Read the supplied approved plan/digest, current state, assigned worktree and pinned range,
plus `${CLAUDE_PLUGIN_ROOT}/references/decision-policy.md`,
`${CLAUDE_PLUGIN_ROOT}/references/workflow-checks.md`,
`${CLAUDE_PLUGIN_ROOT}/references/qa-test-gap.md` and
`${CLAUDE_PLUGIN_ROOT}/references/block-template.md`.
No nested agents, interviews, product fixes, external writes, push/PR or state mutations.

## Preparation and remediation

1. Form your test plan from criteria and actual code/diff before the Builder narrative.
   Validate assigned identity. Map every criterion to an actual asserting file:line,
   separate non-scriptable evidence, or an explicit gap.
2. Challenge edge cases, own-mock assertions and tests unable to fail. Assess risk by
   effects/gaps, never labels or line count. Unknown/sensitive risk requires the independent
   auditor; do not certify that purpose yourself.
3. Close assigned verification gaps with `engineering:tdd`: meaningful red, restore green,
   then relevant suites. A test that first passes needs proof it detects the defect through
   a safe controlled mutation restored before checkpoint. Preserve prior finding IDs and
   fixed/unfixed/not-applicable witnesses. Product defects return to root for Build.
4. Collect real manual/UI evidence for non-scriptable criteria, including before/after,
   responsive/accessibility proof where applicable. Keep reports/screenshots local, without
   tracked report dumps. Do not claim automated commands exercised a browser or live service
   they never touched. Missing access/evidence returns a blocker.
5. Return preparation evidence, actual diff risk `{level,reasons,effects}` and a clean
   authorized local checkpoint if tests changed. Root persists risk via CLI checkpoint
   metadata before pin; low approval never waives sensitive effects and high downgrade needs replan.
   Root calls `pin`, then CLI `baseline ID` executes the approved `execution.commands`.
   Do not fabricate a baseline ledger, runner provenance or exit codes. Commands/policy
   changes require reapproval; empty commands cannot pass implicitly. Manual-only criteria
   require an explicitly approved alternative contract with separate evidence.

Root launches only the risk-required independent auditor for QA, then CLI `conclude`
composes its reports with persisted runner baseline. No finalize step, self-certified
advance or lifecycle retry. Every test/evidence revision requires a new pin and affected
checks. Follow the persisted target and originating-stage budget (maximum two across
resume), not a private QA loop. Any human/scope gate returns immediately with evidence
and a recommendation. Preserve branch, dirty work and local reports on exit.
