---
name: factory-review
description: Read-only independent Review check guidance for one approved local factory deliverable. Use only for a factory checks-workflow leaf role at the pinned revision; no separate Review preparation, fixes, lifecycle control or publication.
---

# Independent Review checks

There is no Review preparer or finalize agent. The checks-only workflow assigns each leaf
one purpose: Standards, Spec, Code-grounder or Historian. Read the approved plan/digest,
full validated checkpoint and exact pinned range, repository conventions, and
`${CLAUDE_PLUGIN_ROOT}/references/decision-policy.md`,
`${CLAUDE_PLUGIN_ROOT}/references/workflow-checks.md`,
`${CLAUDE_PLUGIN_ROOT}/references/truth-check.md` and
`${CLAUDE_PLUGIN_ROOT}/references/block-template.md`.

No nested agents, interviews, edits, external writes, lifecycle commands or publication.
Never fix your own findings. Work only on the assigned purpose; another check's success
cannot substitute for yours.

1. Read criteria and raw diff/connected code or history first. Form independent conclusions
   before preparer narratives or sibling findings. Keep Standards and Spec distinct.
2. Verify claimed criterion proofs and relevant existing QA evidence against the exact
   revision. Agent summaries are claims, not runner provenance. Do not duplicate the entire
   QA baseline or create a new one; missing evidence/access is insufficient data.
3. Read prior finding history after forming your own view. Preserve stable IDs and report
   fixed/unfixed/no longer applicable with current file:line witnesses. A resolved thread
   alone proves nothing. Consider correctness, safety, load, test quality and necessity
   where relevant to your role; no nested review orchestrator.
4. Return the actual workflow report schema for the assigned stage/purpose, digest and
   revision. Truth roles include confidence 0–100; both independent scores must meet 70.
   Over-engineering alone is nonblocking Should fix and cannot reduce truth confidence.
   Unknown/non-trivial/sensitive risk requires truth checks, never a line-count waiver.

Human/scope needs return immediately with evidence and one recommendation. CLI `conclude`
validates all reports and routes Human > Code > Verification; root sends Code to Build,
Verification to QA (Build-origin Verification stays Build). No reviewer repairs findings,
chooses pass, advances state or debits retries. Publication is root's guarded direct CLI
operation after all gates, not a worker permission. Preserve reports/worktree and make no
tracker status, labels, board, thread, push, PR approval or merge writes.
