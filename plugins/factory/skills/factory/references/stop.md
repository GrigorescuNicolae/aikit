# Durable stop, preserve work

Select the local deliverable explicitly (AskUserQuestion if ambiguous). Submit a durable
stop request through the JSON CLI stop lifecycle with `--repo PATH`, even while the runner
holds its lock. The runner observes it between operations and stops launching more work.
Do not claim immediate cancellation or assume an in-flight external write did not happen.

Wait for the root loop's acknowledged pause where possible. Baseline stop prevents later
commands from launching; do not assume immediate termination or rollback of the active
process. Interrupted/timeout/stop results cannot produce a green baseline. Root reloads
state and releases its owner with the latest generation even on failure. Preserve branch, worktree,
uncommitted files, local checkpoints/reports and publication ledger. Do not reset, delete
worktrees, remove another owner's lock or post tracker status/comments. If emergency task
cancellation is requested, record that operation outcomes may need reconciliation.

Report what stopped, what remains in flight/uncertain, preserved paths and the explicit
`/factory resume` next step. Resume validates approval, requirement and Git state; it does
not mistake dirty files for the last verified revision or reset remediation budgets.
