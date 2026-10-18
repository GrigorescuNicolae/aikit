---
name: factory-qa
disable-model-invocation: true
description: Optionally strengthen tests in an explicitly approved behavior-preserving scope, with TDD, the real runner and independent review after edits. Standalone use needs no full Plan ceremony; product fixes and new dependencies require a human gate.
argument-hint: "[deliverable ID or test scope]"
---

# Optional test improvement

Read `${CLAUDE_PLUGIN_ROOT}/references/command-contract.md`,
`${CLAUDE_PLUGIN_ROOT}/references/qa-test-gap.md` and
`${CLAUDE_PLUGIN_ROOT}/skills/factory/references/run.md`.
You are the interactive root. QA is optional and standalone; do not require a full Plan
interview or run it after every Build. Never invoke another public command automatically.

1. Agree a small contract: exact target/base, allowed test paths (editPaths), intended test
   gaps, authority (documented behavior or explicitly agreed scope), behavior-preservation,
   criteria and executable command argv/cwd/timeouts. Persist kind:test-improvement with
   editPaths and explicitly approve the contract.
   Existing approved context may be reused when exact; missing scope is not a mandate to
   repeat the whole specification ceremony. Ambiguous behavior needs a human decision.
2. Capture the invoking checkout, claim/reconcile and select begin command qa with a unique
   assigned test-improver context preparerId. Call start with captured currentWorktree to
   assign/revalidate the tree, then launch that separate Agent with this identifier. Supply
   `${CLAUDE_PLUGIN_ROOT}/references/test-improver-role.md`, approved paths and authority. The worker invokes engineering:tdd and verification-before-completion.
   Stay within test changes: product fixes, changed behavior and new dependencies require a
   human gate and renewed scope approval, never a silent "necessary" fix.
3. After edits, root pins the clean revision and executes approved commands through the
   actual CLI baseline runner. Record criterion proofs honestly; tests that cannot fail for
   the claimed reason are not evidence. Preserve meaningful red/green records where feasible.
4. Obtain your own separate independent review of these QA edits at the new revision using
   `${CLAUDE_PLUGIN_ROOT}/references/reviewer-role.md` and engineering:ponytail-review.
   A previous Build review cannot cover newly changed tests. Require spec/authority,
   correctness and tests coverage; no nested reviewers. CLI conclude validates the report.
5. At most two in-scope remediation rounds, with real reruns and fresh independent review
   after changes. Preserve the budget on resume. No full pipeline rerun by ritual; reverify
   the affected contract and all required runner/acceptance evidence. Failure, missing review
   or pending mandatory proof remains blocked/incomplete, not successful test improvement.

Release ownership in finally. No product implementation, push/PR or publication here.
End with result, evidence, blockers, and ONE recommended next action with its reason.
A recommendation is not authorization; never launch `/factory-publish` or `/factory-build`.
