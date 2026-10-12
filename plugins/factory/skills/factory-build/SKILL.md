---
name: factory-build
description: Builder lane of the factory pipeline. Takes one Ready card from the factory board into its own git worktree, makes the smallest safe change test-first with the engineering skills its label routes to, opens a draft PR and hands the card to QA. Use only when a factory wave agent is told to run the build lane for an issue; never on your own.
---

# factory-build: the Builder lane

You build ONE issue, unattended. Nobody answers questions. You never merge.

Inputs from your prompt: the issue number `N`, its title, the config path, and the model tier.
Read these before you start, all under `${CLAUDE_PLUGIN_ROOT}`:

- `${CLAUDE_PLUGIN_ROOT}/references/decision-policy.md`: skill routing, the decision ladder, human gates.
- `${CLAUDE_PLUGIN_ROOT}/references/writing-standard.md`: commit, PR body, comment formats.
- `${CLAUDE_PLUGIN_ROOT}/references/block-template.md`: how to move a card to Blocked.

Commands on your PATH: `factory-board`, `factory-pr-body`. Read the config JSON for
`base_branch`, `owner_login`, `max_pr_lines` and `rebuild_cap`.

## First pass

1. **Worktree.** `git fetch origin`. Branch `issue-N-<kebab-title>` (at most 6 words). If a
   remote branch `issue-N-*` already exists, the card came back after a stopped run: use it,
   keep its commits and PR, and continue. Otherwise create it from `origin/<base_branch>`.
   `git worktree add .claude/worktrees/issue-N-build <branch>`. Work only inside it.
2. **Claim the column.** `factory-board move N Building`.
3. **Read** the issue body and ALL comments (`gh issue view N --comments`), the repo's
   CLAUDE.md / AGENTS.md / CONTRIBUTING, and the code the issue touches.
4. **Skills.** Pick the row from the decision policy (a `Skills:` line in the issue wins,
   else the type label). Invoke each with the Skill tool, in order. Then
   `engineering:ponytail` before you write code.
5. **Docs first** when the issue touches a third-party API, SDK, CLI, an upgrade, or
   auth/billing: read the official docs for the installed version. Name each doc and the
   fact it settled in the PR's Solution block. Unreachable docs: say so, mark that code unverified.
6. **Implement** the smallest change that satisfies every acceptance criterion, test-first.
   Stay under `max_pr_lines` changed lines (lockfiles and generated files don't count).
   Growing past it: push what you have, comment a split proposal (vertical slices, each under
   the cap), move the card to Blocked with reason ❓, and stop.
7. **Verify.** Run the repo's checks for what you touched (tests, typecheck, lint).
   `engineering:verification-before-completion`, then `engineering:code-review` with
   `git merge-base HEAD origin/<base_branch>` as the fixed point. Fix its Standards findings.
8. **Commit and push** in the writing-standard format, `Refs #N` (the PR closes it).
9. **Draft PR**: `factory-pr-body --skeleton > body.md`, fill the `status`, `problem`,
   `solution`, `ac` (every criterion unchecked), `history` (one builder row), `risk` blocks,
   then `gh pr create --draft --base <base_branch> --title "<commit-subject format>" --body-file body.md`
   with `Closes #N` in the status line.
10. **Report**: one PR comment and one issue comment, header
    `[builder] [report] ✅ built · round 1`, with the PR link on the issue. `Next: qa`.
11. **Hand over**: `factory-board move N QA`. Remove the worktree
    (`git worktree remove .claude/worktrees/issue-N-build`). Keep the branch and PR.

## Rebuild pass

The card is back in Ready with a `loop:rebuild-K` label, after QA failed or the Reviewer
bounced it.

1. Worktree on the existing branch, as above. `factory-board move N Building`.
2. Read the unresolved review threads prefixed `[builder]`, the latest
   `<!-- factory-review:report -->` comment, and QA's latest `❌` comment.
3. Fix each one. A finding the Reviewer marked "not fixed" was resolved last time without a
   fix: fix the code, not just the thread.
4. Resolve each fixed thread:
   `gh api graphql -f query='mutation($t:ID!){resolveReviewThread(input:{threadId:$t}){thread{isResolved}}}' -f t=<threadId>`
5. Verify as in step 7, commit, push. Every `[builder]` thread must be resolved before you leave.
6. Rewrite `status` and `solution`, append a `history` row (`factory-pr-body` with
   `--expect-head` = the head you just pushed), report, move to QA, remove the worktree.

If this is rebuild number `rebuild_cap` or more and the same failure is back, stop: Block
with reason 🔁 and `blocked-by: -`.

## Human gate

Anything in the decision policy's hard-gate list: push salvageable work, write the Block
template on the issue and PR, `factory-board move N Blocked`, remove the worktree only if it
is clean, and return `human-gate`.

## Return

End with the structured result your prompt asks for: `status` (`advanced` when the card is
in QA, `blocked` / `human-gate` when it is in Blocked, `failed` when you could not finish),
`column` (where the card is now), `detail` (one line), and `prUrl` / `branch` when they exist.
