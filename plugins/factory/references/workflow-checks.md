# Workflow-managed checks

A factory worker does not spawn agents. The root workflow launches independent read-only
checks, then starts a new worker to finalize the lane. Never invoke an orchestration skill
that requires nested agents from inside a worker.

## Modes

The workflow names the mode in the prompt:

- **prepare**: establish the worktree and immutable range, perform the lane's local work,
  then return a checkpoint or a terminal exit. Never claim an independent check ran locally.
- **finalize**: read the supplied checkpoint, check results and decision. Continue on the
  same worktree/revision; do not repeat preparation or substitute a new branch tip for the
  reviewed SHA. Only this worker publishes successful lane handoffs.

A preparation may report an existing terminal exit for an actual bounce, human gate or
failure. Builder and Reviewer success requires `prepared`, not an early `advanced` return.
Ordinary QA may finish in prepare only with explicit `auditRequired: false`. Sensitive
or unknown risk cannot return an unaudited successful handoff.

## Checkpoint

Return these fields through the workflow schema:

- `status: prepared`, `column`, `detail`;
- `headSha`, `baseSha`, `mergeBaseSha`: full commit SHAs, resolved locally;
- `worktree`: absolute worktree path at `headSha`, with no product edits left uncommitted;
- `prUrl` (empty before a Builder creates its PR), `branch`;
- `remoteHeadSha`: remote/PR head before local changes, empty only for a new unpublished
  Builder branch. Preserve it across rechecks; it is distinct from the local `headSha`.
- `changedLines`: additions plus deletions for the pinned range, excluding generated files;
- `labels`: actual issue labels;
- `truthGate`: config's `off`, `non-trivial` or `always`; `truthThreshold`: config's number;
- `auditRequired`: true for sensitive QA changes (auth, money, security or data-loss), false
  only after checking the diff as well as labels;
- `revisionAttempt`: 0 initially, incremented for a new checkpoint after Builder fixes.

Keep local preparation findings/hypotheses in worktree-local `prepared-review.md` (outside
tracked content), so the finalizer can recover them. Verifier siblings must not read this
file, other reviewers' findings or other check results. They form their own view first.
Do not commit temporary preparation notes or accidentally include them in the next diff.

## Check reports

Every check returns `headSha`, `baseSha`, `mergeBaseSha`, `status` (`complete` or
`insufficient_data`) and `findings`. Each finding has `category` (Code, Verification,
Human, Over-engineering), `detail` with class/severity/criterion and file:line evidence,
and `blocking` (true for actionable Blocker or Should fix, false for a Nit).

Truth checks also return numeric `confidence` (0–100), or `insufficient_data` status if
confidence cannot be established. Over-engineering is always Should fix, nonblocking on
its own and does not lower confidence. A taste concern is not a code defect.

Keep Standards and Spec reports separate in the handoff/report. A clean Standards result
cannot cancel a Spec finding, or vice versa. The workflow computes a decision from all
required results; a finalizer cannot turn a failed gate into a success.

## Finalize safety

The prompt supplies `{prepared, checks, decision}`. Read every required result before any
successful handoff. Missing data, a failed gate or a different revision is not permission
to redo the check yourself. Report the unavailable evidence and follow the failure/block
contract supplied by the workflow.

Publication is lane-specific:

- **Review:** live PR head must equal the ORIGINAL prepared `headSha` before publication.
  Never approve a moving branch or substitute the latest SHA for the reviewed one.
- **Build/QA:** first verify local HEAD equals reviewed `headSha`. For an existing PR/remote
  branch, verify the live remote equals the captured `remoteHeadSha` BEFORE pushing your
  new checkpoint. First Build has no PR yet. Push normally, never force, then verify the
  remote/live PR equals reviewed `headSha` before body edits or handoff. A concurrent remote
  advance is not your own checkpoint: stop rather than overwrite it.

All `factory-pr-body` edits use `--expect-head` with the reviewed `headSha`. No additional
code/test/evidence commit may be created after a passing checkpoint: return a new prepared
checkpoint for checks first. Any mismatch/helper refusal stops publication/readiness.
Recheck head immediately before readiness and labels. This is not an atomic GitHub
transaction: an external push can race the updates; stop if observed and invalidate
merge-ready rather than silently approving a different revision.

Do not merge. Preserve work on failures. Remove a worktree only when clean, with no force.
