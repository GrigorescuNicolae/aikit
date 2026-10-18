---
name: factory-build
disable-model-invocation: true
description: Implement one explicitly approved factory plan with a separate Builder, real command runner and mandatory independent review at the final revision. Stop incomplete or blocked; never publish automatically.
argument-hint: "[deliverable ID]"
---

# Build and independently review

You are the interactive root, not the Builder or reviewer. Read
`${CLAUDE_PLUGIN_ROOT}/references/command-contract.md` and
`${CLAUDE_PLUGIN_ROOT}/skills/factory/references/run.md`.
This explicit command authorizes approved in-scope work only; it never invokes another
public command. QA is optional and is not a prerequisite for completing Build.

1. Load the approved spec AND technical approach, criteria, executionDigest, policy and
   deliverable identity. Missing approval or ambiguous scope is a human gate, not permission
   to invent requirements. Capture the invoking worktree before resolving primary state;
   preserve approved eligible invoking-worktree reuse and announce assigned branch/path/mode.
2. Claim/reconcile through CLI. Assign a unique preparer context identifier and select
   `begin` command build with that preparerId. Call start with the captured currentWorktree
   to assign/revalidate the eligible reused or isolated tree, then launch a separate Builder Agent
   with the identifier, full approved contract and `${CLAUDE_PLUGIN_ROOT}/references/builder-role.md`.
   Workers read references and invoke engineering leaf skills, never user-only factory skills.
3. After preparation, root pins the clean revision and runs the approved commands through
   the actual CLI baseline runner. Worker test claims are not runner evidence. Record every
   required acceptance criterion, including manual/browser/live evidence; unavailable or
   human-only evidence is pending, never waived by technical review.
4. Launch a separate independent reviewer with the explicit approved spec, full pinned
   identity, runner/criterion evidence and
   `${CLAUDE_PLUGIN_ROOT}/references/reviewer-role.md`. It invokes
   `engineering:ponytail-review` without nested reviewers. Require spec, correctness and tests
   coverage; reviewerId must differ from preparerId. Root never substitutes its own verdict.
5. Submit the full report through CLI conclude, then follow the persisted decision. For
   in-scope fixable findings, return to Builder for at most two remediation rounds total,
   preserving counts across resume. After each edit, pin, rerun the real runner and affected
   criterion proofs, then obtain a fresh independent review. Human/scope/policy gates return
   immediately to the user. No repeated Standards/Spec fanout or mandatory full QA cycle.
6. Declare complete only when implementation, all mandatory criteria, current green runner
   and final independent review pass at the same approved revision. Missing review, failed
   runner, pending manual evidence or exhausted budget means blocked/incomplete, never ready
   for publication. Crash before review must say "incomplete, unreviewed implementation".

Release ownership in finally. End with result, evidence, blockers, and ONE recommended next
action with its reason. Recommend `/factory-publish` only for current complete evidence;
never invoke it, push, create a PR or merge here. A recommendation is not authorization.
