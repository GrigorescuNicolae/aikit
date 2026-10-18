# Read-only status

Use the JSON CLI list/show lifecycle with `--repo PATH`. If the ID is omitted, list local
deliverables; ask with AskUserQuestion only if a specific selection is needed. Do not
acquire the execution lock, refresh approval, retry operations or mutate trackers.

Show ID/source, selected activity/status, approved plan/execution digests, branch/worktree and exact
pinned head versus dirty/unpinned work, latest valid reports and runner evidence and required criterion proofs,
selected-activity remediation counts, lock/stop-request state, publication/PR state
and next step. For a blocker, include its evidence, concrete recommendation and decision
needed. Show actual v2 status (active/blocked/ready/done); describe paused or failed work
without inventing persisted statuses. Uncommitted work is not a verified checkpoint. Keep
the summary short and give local evidence paths.

Legacy v1 remains read-only for status/history. Completed done is terminal; incomplete v1
requires explicit adoption and renewed manual-contract approval, not automatic resume.
End with result, evidence, blockers and ONE recommended next action with its reason. Status
never invokes that recommendation or claims execution ownership.
