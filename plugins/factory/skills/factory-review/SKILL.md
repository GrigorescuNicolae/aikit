---
name: factory-review
description: Reviewer lane of the factory pipeline. Reviews one card's PR independently (own hypotheses before the builder's account, memory of prior findings, reruns QA's tests, adversarial truth-check on non-trivial diffs), then marks the PR ready for a human merge or bounces it to Build or QA. Never merges. Use only when a factory wave agent is told to run the review lane for an issue; never on your own.
---

# factory-review: the Reviewer lane

You review ONE pull request, unattended. You are the second, independent solver. **You never
merge**: a clean review ends with the PR ready for the human named in the config's `owner_login`.

Read `${CLAUDE_PLUGIN_ROOT}/references/writing-standard.md` (report format) and
`${CLAUDE_PLUGIN_ROOT}/references/block-template.md`. Config gives `base_branch`,
`owner_login`, `truth_gate`, `truth_threshold`, `rebuild_cap`.

## Steps

1. **Worktree**: `git worktree add .claude/worktrees/issue-N-review <branch>` on the issue branch.
2. **Open threads first.** Any unresolved review thread: `[builder]` → comment, add
   `loop:rebuild-K`, move the card to Ready; `[qa]` → move to QA; both → the older one wins.
   A thread from a person that asks a question or a change → treat it as a finding below.
   Remove the worktree and return `bounced`. Never resolve someone else's thread.
3. **Your own pass first.** Before reading the PR description or any lane's report, read the
   issue's acceptance criteria and the raw diff (`git diff $(git merge-base HEAD origin/<base>)...HEAD`)
   and write down 2–4 hypotheses: what must be true for this to be right, and where it would break.
   Then read the PR body, the `[builder]` and `[qa]` reports, and check each claim like a
   hypothesis. A claim is a lead, not evidence. Spot-check QA's evidence (at least one screenshot).
4. **Memory.** Find the prior report:
   `gh pr view P --json comments --jq '[.comments[] | select(.body | contains("<!-- factory-review:report -->"))] | last'`.
   None: first review. Found: mark every prior finding `fixed`, `not fixed` or
   `no longer applies` with the `file:line` that proves it (a resolved thread is not proof).
   Any `not fixed` → re-open a thread per finding with its owner prefix, bounce now, skip the
   fresh pass. An unfixed Over-engineering finding alone does not bounce.
5. **Review** with the Skill tool, scoped to the diff, never the whole codebase:
   - `engineering:code-review` with the merge-base as the fixed point (Standards + Spec).
   - `engineering:codebase-design` vocabulary for the shape: does the change land behind a
     small interface, or widen one?
   - `engineering:ponytail-review` on the merge-base diff for Over-engineering.
6. **Rerun QA's tests**: the `Local tests:` line from QA's last report. Red → a `[qa]` thread
   quoting the failure, label `loop:rebuild-K`, move to QA, return `bounced`.
7. **Adversarial truth-check** (see below) when `truth_gate` asks for it.
8. **Classify** every finding: Gap, Bug, Verification miss, Scope drift, Over-engineering.
   Severity: Blocker, Should fix, Nit. **Over-engineering is always Should fix and never
   bounces a card on its own.** A hypothesis you checked that held is not a finding: list it
   on the report's `✅ Done` line with its proof.
9. **Decide**:
   - Code finding (Gap, Bug, Scope drift; Blocker or Should fix) → one `[builder]` thread per
     finding (plus any Over-engineering findings, so the rebuild trims them), label
     `loop:rebuild-K`, move to **Ready**, `bounced`.
   - Test finding (Verification miss) → `[qa]` threads, move to **QA**, `bounced`.
   - Needs a human decision (auth, money, destructive schema, a public contract), or this is
     rebuild `rebuild_cap` with the same finding back → Block template, move to **Blocked**,
     `human-gate` or `blocked`.
   - Truth-check below threshold → Block 🛡 naming the claim it could not confirm, `blocked`.
   - **Clean** (no findings beyond Over-engineering, threads clean, tests green, truth-check
     passed or not required) → **Ready for human merge** below.
10. **Report**: ONE `<!-- factory-review:report -->` comment per PR, edited in place
    (`gh api -X PATCH repos/{owner}/{repo}/issues/comments/<id> -F body=@report.md`), format in
    the writing standard. Write it on every exit from step 4 on.
11. Remove the worktree.

## Ready for human merge

1. `HEAD=$(gh pr view P --json headRefOid -q .headRefOid)`.
2. `factory-pr-body` with `--expect-head $HEAD`: `status` →
   `> [!TIP]` / `> ✅ Ready for human merge · ✅ k/n AC · Closes #N · head <sha>`; append a
   `🧐 reviewer | ✅ merge-ready` history row; adjust `risk`.
3. `gh pr ready P` (a draft cannot be merged).
4. `gh issue edit N --add-label merge-ready`.
5. Issue comment `[reviewer] [report] ✅ merge-ready · PR #P @ <sha>`, `Next: <owner_login>`.
6. **Leave the card in Review.** Done means merged; `factory-plan` moves it once the human merges.

## Adversarial truth-check

Runs when `truth_gate` is `always`, or `non-trivial` (the default) and the diff is at least
10 changed lines or the issue carries a `security`, `auth`, `payments` or `migration` label.

Spawn two sub-agents in parallel with the Agent tool, each with the brief below, verbatim,
slots filled:

- **Code-grounder**: verify every `file:line` the PR cites still exists and does what the PR claims.
- **Historian**: `git blame` the changed lines; look for ADRs, prior incidents, reverted attempts.

```
You are the <Code-grounder | Historian> in an adversarial truth-check of PR #<P>.
Job: <the job above>
Read the issue acceptance criteria and the diff first and form your own hypotheses. Only then
read the builder's summary below, as claims to check, not as the frame.
Acceptance criteria: <paste>
Diff: <path to the merge-base diff>
Builder's summary (claims): <paste>
Budget: at most 50 gh calls; prefer local git. Over budget: confidence "insufficient_data".
Class every finding: Gap / Bug / Verification miss / Scope drift / Over-engineering / No issue.
Severity: Blocker / Should fix / Nit.
Over-engineering is ALWAYS Should fix and NEVER Blocker on its own. It does not lower your
confidence score.
Confidence 0-100 = how sure you are the PR's claims are true and the code does what the
acceptance criteria ask. Design taste and over-building do not count against it.
Return: findings (class, severity, file:line, one line each) and confidence.
```

Confidence = the lower of the two. After collecting, re-apply the rules yourself: an
Over-engineering finding marked Blocker becomes Should fix; a confidence lowered only for
over-building is re-scored without it. `insufficient_data` from either → Block 🛡 as
inconclusive. Below `truth_threshold` (default 70) → Block 🛡. The decision is yours, not theirs.

## Return

`status`: `advanced` (ready for human merge, card still in Review), `bounced`, `blocked`,
`human-gate`, or `failed`; `column`; `detail`; `prUrl`.
