---
name: factory-publish
disable-model-invocation: true
description: Explicitly publish one currently verified factory deliverable through humanized prose and the existing guarded CLI publisher. Preserve exact revision, remote and native GitHub issue-link policy; produce one PR without merge.
argument-hint: "[deliverable ID]"
---

# Explicit guarded publication

Only an explicit user invocation of this command authorizes publication now. Plan approval,
Build readiness and a recommended next action are not an invocation. Read
`${CLAUDE_PLUGIN_ROOT}/references/command-contract.md`,
`${CLAUDE_PLUGIN_ROOT}/references/publication.md` and
`${CLAUDE_PLUGIN_ROOT}/references/writing-standard.md`.

1. Inspect current state before claiming. A completed done record is terminal: report its
   existing result, never republish. Legacy v1 is read-only and needs explicit adoption and
   reapproval if incomplete; no automatic legacy run.
2. Claim/reconcile and use begin command publish only for this explicit invocation. Verify
   exact approved plan/execution and full revision, all mandatory acceptance evidence,
   green code-executed runner and independent final review. QA is optional, not a mandatory
   stage. Later QA/code/test changes invalidate affected proof and require fresh review.
   Missing review, dirty/stale work, pending manual/browser evidence or uncertain operation
   outcomes block publication. A standalone technical-only Review does not grant eligibility.
3. Draft factual title/body with scope, criterion proofs, real commands/results, verified SHA,
   risks and limits. Invoke productivity:humanizer for public prose only; never change
   commands, identifiers or evidence. Never hand-author closing keywords.
4. Call the existing guarded CLI publish directly; do not create a second publisher or
   delegate state/provider writes. Preserve normal push of exact SHA, remote/base checks,
   operation ledger and retry reconciliation, one intended PR and outside human text.
   Approved githubIssueLink:true uses only provider-generated native linking to the validated
   GitHub source/default branch. Comments/ADO links remain separately gated by policy.
   Unknown outcomes need read-back, never blind resend; observed races stop the operation.
5. Successful publish already finishes done; no second advance. Reload and release the same
   owner with latest generation in finally, preserving work and uncertain results on failure.

Never merge, approve a PR, force-push, auto-complete, change tracker status/control labels or
write unapproved backlinks. No new live actions beyond the approved publication policy.
End with result (PR URL if verified), evidence, blockers, and ONE recommended next action
with its reason. A recommendation is not authorization or an automatic next command.
