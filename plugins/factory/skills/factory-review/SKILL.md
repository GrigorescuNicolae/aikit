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

Read `${CLAUDE_PLUGIN_ROOT}/references/workflow-checks.md`. The prompt selects prepare or
finalize. Never spawn agents or invoke the nested `engineering:code-review` orchestrator.

## Prepare

Resolve the existing PR and pin its full live head, base and merge-base. `remoteHeadSha`
is the same live PR head for Review. Fetch the exact
head and use a detached worktree at that SHA. Perform Steps 2–6 below, keeping hypotheses
and local findings in worktree-local notes for the finalizer. A real early bounce/gate
returns its terminal result. Otherwise return `prepared` with the immutable range, actual
labels/changed-line count and config truth gate. Do not mark ready, apply merge-ready or
clean up the worktree yet. Independent checks have not happened.

The root workflow runs Standards and Spec as separate read-only agents using the shared
engineering code-review leaf briefs, plus Code-grounder/Historian when the truth gate
requires them. They never see one another's findings or your local hypotheses.

## Finalize

Read the original checkpoint, all independent results, the workflow decision and your local
preparation notes. Check HEAD and live PR head still equal the ORIGINAL `headSha`. A moved
head means failed: preserve the branch, stop publication and require fresh preparation.
Never replace the prepared SHA with a newly captured one.

Continue Steps 8–11 below, including reporting on failure. Keep Standards and Spec reports
separate; summarize neither as performed if it is missing. Combine their actionable
findings with your local pass without allowing one clean axis to cancel another. A failed
required check or inconclusive/below-threshold truth decision is Block 🛡, not merge-ready.
The finalizer can be stricter than the computed gate, never less strict.

## Steps

1. **Worktree**: `git worktree add --detach .claude/worktrees/issue-N-review <headSha>`
   at the pinned PR head. Resolve/fetch the base and merge-base before the local pass.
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
   - Standards + Spec: separate root-workflow checks after preparation, not a Skill invocation here.
   - `engineering:codebase-design` vocabulary for the shape: does the change land behind a
     small interface, or widen one?
   - `engineering:ponytail-review` on the pinned merge-base diff for correctness, safety,
     load, tests, speed and leanness. Only actual Over-engineering is nonblocking by itself.
6. **Rerun QA's tests**: the `Local tests:` line from QA's last report. Red → a `[qa]` thread
   quoting the failure, label `loop:rebuild-K`, move to QA, return `bounced`.
7. **Adversarial truth-check**: root-workflow Code-grounder/Historian checks when required;
   preparation returns a checkpoint, then Finalize consumes the results (see below).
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

1. Compare `gh pr view P --json headRefOid -q .headRefOid` with the ORIGINAL prepared
   `headSha`. Different: return failed; never approve unreviewed code.
2. `factory-pr-body` with `--expect-head <prepared headSha>`: `status` →
   `> [!TIP]` / `> ✅ Ready for human merge · ✅ k/n AC · Closes #N · head <sha>`; append a
   `🧐 reviewer | ✅ merge-ready` history row; adjust `risk`.
3. Recheck live head, then `gh pr ready P`. A head mismatch/helper failure stops readiness.
4. Recheck live head, then `gh issue edit N --add-label merge-ready`. An observed concurrent
   push invalidates readiness: remove merge-ready and report failed. The checks are not an
   atomic GitHub transaction; record the exact reviewed SHA.
5. Issue comment `[reviewer] [report] ✅ merge-ready · PR #P @ <sha>`, `Next: <owner_login>`.
6. **Leave the card in Review.** Done means merged; `factory-plan` moves it once the human merges.

## Adversarial truth-check

Runs when `truth_gate` is `always`, or `non-trivial` (the default) and the diff is at least
10 changed lines or the issue carries a `security`, `auth`, `payments` or `migration` label.

The ROOT WORKFLOW starts two independent read-only agents with
`${CLAUDE_PLUGIN_ROOT}/references/truth-check.md`: Code-grounder and Historian. A worker
must not try Agent, substitute local self-review, or pretend the independent checks ran.

Confidence is the minimum of both reported numeric scores. Either insufficient_data,
missing result or mismatched SHA/range blocks. Below `truth_threshold` (default 70) blocks;
70 passes threshold 70. Over-engineering findings normalize to nonblocking Should fix and
must not lower confidence. If a check explicitly scored only design taste, its evidence
is unusable: request a fresh check, never fabricate a replacement score.

## Return

Prepare returns the workflow `prepared` checkpoint or a genuine early exit. Finalize
returns `status`: `advanced` (ready for human merge, card still in Review), `bounced`, `blocked`,
`human-gate`, or `failed`; `column`; `detail`; `prUrl`.
