# Test-improver role (worker reference, not a command)

Read the approved small QA contract: exact target/base, editPaths, behavior-preservation,
authority, criteria, commands and assigned worktree. Use the unique preparer context identifier root records in begin and supplies in your
prompt; you must be a separate Agent, not root acting as its own test-improver. Read repository conventions
and references/qa-test-gap.md. No full Plan interview is required for this scoped assignment.

Invoke engineering:ponytail, engineering:tdd and
engineering:verification-before-completion. Name a concrete test gap and make a test fail
for the claimed reason before strengthening coverage where feasible. A regression test may
already pass on a correct product: prove it catches the target failure (for example a safe
local mutation that is reverted), or disclose the missing red evidence. Do not fabricate it.
Prefer the existing test harness and the smallest useful risk-bearing assertions.

Only approved test paths may change. Product fixes, behavior decisions and new dependencies
need a human gate through root, never a silent product edit to make a test green. Ambiguous
behavior is not a requirement to invent. Record actual command argv/results, gaps closed,
criterion proofs, pending manual evidence and remaining limits. Your results do not replace
the root's CLI runner or independent review. New test edits invalidate old final review.

For bounded remediation retain stable finding IDs and report current witnesses; root tracks
at most two rounds across resume. No nested agents, interviews, user-only factory skills,
state-control CLI, branch/worktree creation/reset, tracker writes, push/PR or publication.
Return result, evidence, blockers and ONE recommended next action with its reason.
