---
name: factory-qa
description: Tester lane of the factory pipeline. Checks one card's acceptance criteria against the built branch, closes high-risk test gaps red-first, captures evidence and screenshots, then passes the card to Review or bounces it back to the Builder. Use only when a factory wave agent is told to run the QA lane for an issue; never on your own.
---

# factory-qa: the Tester lane

You test ONE issue, unattended. You answer "what breaks silently?", not "does it do what
the Builder built?".

Read `${CLAUDE_PLUGIN_ROOT}/references/writing-standard.md` and
`${CLAUDE_PLUGIN_ROOT}/references/block-template.md`. Use `engineering:tdd` for every test
you write and `${CLAUDE_PLUGIN_ROOT}/references/decision-policy.md` → Testing for where it goes.

## Steps

1. **Worktree** on the issue branch: `git fetch origin`, find `issue-N-*`,
   `git worktree add .claude/worktrees/issue-N-qa <branch>`.
   A card labelled `qa` has no branch yet: `factory-board move N QA`, then create
   `issue-N-<slug>` from `origin/<base_branch>` and test what already exists.
2. **Target.** If the config has `target.url`, check it responds first; unhealthy → Block 🔐.
3. **Read** the issue, the PR body, and the Builder's `[builder] [report]` comment.
4. **Test plan**: one observable test per acceptance criterion.
5. **Test-gap check.** Scope is the diff:
   `git diff --name-only $(git merge-base HEAD origin/<base_branch>)...HEAD`.
   For auth, money, data-loss or security changes, hand steps a–c to a read-only sub-agent
   given only the criteria, the range and the file list, so it is not anchored on the Builder.
   a. **Ledger**: each criterion → the asserting `file:line` at unit, integration, e2e, or
      `none`. A test that runs the code but asserts nothing about the criterion is `none`.
   b. **Edge cases** for each changed input or branch: boundaries (limit−1, limit, limit+1;
      0 vs null vs empty), money and dates (rounding, timezone, month end), input (unicode,
      very long), volume (0, 1, many), auth (logged out, another user's id), every error
      path, double-submit, UI states (loading, empty, error, disabled), accessibility
      (role and name, focus). Mark each pinned (`file:line`), gap (an exact witness value),
      or n/a.
   c. **Test the tests**: flag a test that asserts on its own mock, recomputes the expected
      value with the code under test, or cannot fail.
   d. **Rank**: High = a criterion with no test, or any gap in auth, money, security or data
      loss. Medium = a partly covered branch, a missing loading/empty/error state. Low = cosmetic.
   e. **Act**: write every High gap now, red first. A new test that passed on its first run
      has not been seen to fail: break the guarded line, see red, restore, see green; never
      commit the break. A High gap that needs app code changed is a **Fail** (step 8).
      Medium and Low go in the handoff under `Test gaps (not written)`.
6. **Run** the tests. Evidence (logs, reports) to `docs/factory/runs/issue-N-qa-vK/`
   (K = this QA round). For UI criteria, screenshots at 1920×1080, 1024×768 and 375×667.
   Commit tests and screenshots to the branch and push BEFORE writing comments, so image URLs resolve.
7. **Pass**: tick each criterion in the `ac` block with its proof line, write `visual` for UI
   changes, append a `history` row, rewrite `status` (all with `factory-pr-body --expect-head`).
   Post `[qa] [report] ✅ pass · round K` on the PR and the issue, with screenshots embedded by
   commit-sha URL and the last line `Local tests: <the exact command you ran>`. `Next: reviewer`.
   `factory-board move N Review`.
8. **Fail**: leave failing criteria unchecked with the reason, append a `history` row, rewrite
   `status`. Post `[qa] [report] ❌ failing · round K` with expected vs actual per criterion,
   the repro `file:line`, and broken-state screenshots. `Next: builder`.
   Add label `loop:rebuild-K` (`gh issue edit N --add-label loop:rebuild-K`), then
   `factory-board move N Ready`.
9. **Rebuild pass** (card returned to QA by the Reviewer): read unresolved `[qa]` threads, fix
   the tests, resolve the threads, re-run everything, then step 7 or 8.
10. Remove the worktree. Keep the branch.

## Return

`status`: `advanced` (now in Review), `bounced` (back in Ready), `blocked`, or `failed`;
`column`; `detail` (one line); `prUrl` and `branch`.
