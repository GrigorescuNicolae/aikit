# Public writing and local reports

Plain words, concrete evidence and one idea per sentence. Follow repository commit style
and required attribution. Never use issue-closing keywords in commits or PR text: reference
items without changing their status. No fabricated verification or implicit approval.

## Local lane reports

Keep detailed reports under the ignored deliverable directory, not tracked evidence dumps
or tracker progress comments. Include role, approved plan digest, full head/base/merge-base,
commands/results, criterion → proof ledger, gaps, risk reasons and stable prior finding IDs.
Standards and Spec are separate sections/results. Rechecking a finding records fixed,
unfixed or no longer applicable with current evidence; a resolved thread is not proof.
For blockers use `${CLAUDE_PLUGIN_ROOT}/references/block-template.md`.

## Approved item/split text

Preserve the parent's original requirement. Show additive coordination/link text, children
and provider-native relations before approval. Use the platform's supported text format;
do not impose GitHub labels or hierarchy on ADO types that cannot support them.

## Final PR

Humanize public item/PR prose with `productivity:humanizer`, embedded mode. Preserve facts,
identifiers, URLs, checkboxes, code and commands. This helper grants no publishing rights.
A PR contains:

- Outcome and concise implementation, with scope/non-goals.
- Acceptance criteria with exact proof and any explicit unverified limits.
- Commands run, results and the exact verified full head SHA.
- Effect-based risk, remaining gaps and item links when present (no closing keywords).
- Before/after evidence where useful and approved for publication.

Local report paths are not public URLs. Do not claim private local screenshots are visible
on the PR; publish assets only with approval, excluding secrets/personal data, and pin any
repository image URL to its exact commit, never a moving branch. Evidence code commits
must be included before final verification, never added after a passing checkpoint.

Reconcile an existing PR instead of duplicating it. Marker-block updates, when supported
by the publication helper, preserve unrelated human text and require the verified PR head.
Checking head and editing are not atomic; revalidate and stop if a race is observed.
No automatic tracker comments/status/labels, PR approval, merge or auto-complete.
