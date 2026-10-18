# Read-only status

Use the JSON CLI list/show lifecycle with `--repo PATH`. If the ID is omitted, list local
deliverables; ask with AskUserQuestion only if a specific selection is needed. Do not
acquire the execution lock, refresh approval, retry operations or mutate trackers.

Show ID/source, stage/status, approved plan/execution digests, branch/worktree and exact
pinned head versus dirty/unpinned work, latest valid reports and runner baseline evidence,
originating-stage remediation counts, lock/stop-request state, publication/PR state
and next step. For a blocker, include its evidence, concrete recommendation and decision
needed. Distinguish paused, blocked, failed and completed; uncommitted work is not a verified
checkpoint. Keep the summary short and give local evidence paths.
