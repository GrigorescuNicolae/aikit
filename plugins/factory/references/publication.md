# Final guarded publication

Only an explicit user invocation of `/factory-publish` authorizes publication now. The
interactive root selects begin command publish and calls CLI `publish` directly through
Bash with current complete evidence. QA is optional, not a mandatory prior stage. No
publisher worker or finalize agent. Plan/execution approval constrains eventual push/PR,
but a recommendation or Build readiness is not a Publish invocation. No redundant approval
is needed after this invocation when the approved contract remains unchanged.

## Preconditions

1. Read current validated state and generation with the same claim owner. Both plan and
   execution digests must match approval. All required reports/runner evidence must be
   complete at the exact full head/base/merge-base and purpose: current real runner, required
   criteria (including manual/browser/live) and independent final review. Pending human
   evidence blocks publication even after technical review. Pin/checks/publish require
   clean work; no later code/test/evidence commit may reuse green proof.
2. CLI verifies assigned registered worktree/branch/base, local HEAD, origin fetch/push and
   remote base. Remote head must equal the initial or explicitly reconciled snapshot. An
   unexpected advance stops publication; never force push or replace another writer's work.
3. Reconcile publication ledger outcomes before retrying push/create/update. Unknown writes
   pause for read-back; never blindly replay or delete external artifacts as rollback.
   Externally merged/abandoned PRs are reported rather than replaced automatically.

## Text and policy

Root drafts concise title/body with outcome, scope, criterion proofs, actual commands/results,
verified SHA, risk/gaps and textual item reference if present. No ticket is required for an
approved unsplit idea. Apply `productivity:humanizer` in root to public prose only, preserving
facts/identifiers/links/commands. Local report paths are not public URLs. Never publish
secrets/private assets without permission. Follow `references/writing-standard.md`.

Default `execution.publication.trackerBacklink:false` means PR-only publication: no tracker
comment, `pr-link` mutation or native ADO `--work-items` attachment. A textual item reference
in the PR does not mutate the tracker and may remain. Comments/ADO relationships require
an explicitly approved opt-in policy; do not infer permission from the source item.

Separately, approved `githubIssueLink:true` asks the provider to generate `Closes #N` (or
`Closes owner/repo#N`) from the complete validated GitHub source inside the managed PR
section. It verifies the issue is not a PR and the target is the code repository's default
branch BEFORE push. The issue closes only on later human merge into that branch; factory
never merges or closes it directly. No tracker comment is needed. Root/humanizer must not
write closing keywords itself or choose another issue. Missing/false preserves textual-only
behavior and old execution digests. Any policy change requires renewed execution approval.
For native linking, the managed section is placed first in the PR and the generated
closing directive precedes free prose, so code fences or HTML comments cannot swallow it.
Updates preserve outside human text and its relative order after that section. Native-enabled
create/update/reconciliation and final live reads verify this exact position and reference;
a marker, quoted/code example or human-text reference alone is not proof.

## Direct command and result

Call `bin/factory --repo PATH publish ID --generation N --owner TOKEN --file FILE` with
`{title,body}`. The CLI owns the operation ledger, normal push and one intended PR's
create/update/reconciliation. It verifies pushed/PR head equals the verified SHA, preserves
unrelated human text and revalidates around edits; provider read-check/write is not atomic.
Stop on an observed race. Successful `publish` already advances to `done`; do not `advance`
a second time. A resumed `done` deliverable reports its existing result without relaunch.

No merge, PR approval, auto-merge/auto-complete, agent-authored closing keywords, direct
tracker status/control labels or board writes. Disable ADO automatic work-item transitions even with approved
native linking. Approved split/item/additive parent writes use root's separate `external`
lifecycle and ledger, never a final worker. Finally reload state and release the same owner
with latest generation on success or failure, preserving work and uncertain outcomes.

End with result, evidence, blockers and ONE recommended next action with its reason. A
recommendation does not authorize another command. Legacy v1 is read-only; incomplete work
needs explicit adoption/reapproval, never the legacy automatic flow. Completed done stays
terminal regardless of state version.
