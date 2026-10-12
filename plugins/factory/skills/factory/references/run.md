# /factory run

The run loop. Runs in this session; every wave is a background workflow. Run is also resume:
the board holds the state, so a new run picks up where a stopped one left off.

Flags: `--low` / `--high` pick the model tier (else the config's `model_tier`).

## Preconditions

Stop with the reason when any fails:

1. Config exists (`/factory onboard` first).
2. The Workflow tool is available (Dynamic workflows on in `/config`).
3. `git status --porcelain` is empty in the main checkout.
4. **Lock**: `mkdir .claude/factory/run.lock` must succeed, then write the start time into
   `.claude/factory/run.lock/started`. If it already exists, another run is going, or one
   crashed: show its start time and ask whether to take it over. Never run two at once.

## The loop

Repeat until a step says stop.

1. **Plan**: `factory-plan`. It returns `cards`, `sweep`, `flag`, `stranded`, `merged`.
2. **Tidy** before launching (these cards join the next wave, not this one):
   - `merged`: `factory-board move N Done`; `gh issue close N` if still open (the PR usually closed it).
   - `sweep`: `factory-board move N Ready`; comment
     `[orchestrator] [report] ↩️ back to Ready · blockers closed` with `Did: #<cleared_by> closed`.
   - `flag`: comment once (skip if your last comment already says it):
     `[orchestrator] [question] ⚠️ cannot read Blocked by` with the `why`, asking for
     `- #N — why` bullets or `- None.`. Leave the card where it is.
   - `stranded` (a Building card with no live worker: a run stopped mid-build): find the branch
     (`git ls-remote --heads origin 'issue-N-*'`). If `.claude/worktrees/issue-N-build` exists,
     `git worktree remove` it without `--force`; if that fails (dirty, locked), keep it, leave
     the card, and report the path. Otherwise `factory-board move N Ready` and comment
     `[orchestrator] [report] ↩️ back to Ready · stopped mid-build`, branch kept.
3. **Done?** If `cards` is empty: report the final state (see Report) and stop.
4. **Launch**: Workflow tool, name `factory:factory-wave`, args
   `{ configPath: "<absolute path to config.json>", cards: <plan.cards>, tier: "<low|medium|high>" }`.
   It runs in the background; stay responsive. If a lane agent stalls on a permission prompt,
   tell the user which command to allow.
5. **Reconcile** when it finishes: append one line per card to
   `<runs_dir>/<YYYY-MM-DD>.md`: `| #N | <lanesRun> | <finalStatus> | <column> | <detail> |`
   (create the file with a header row if missing). Do not commit it from the main checkout
   mid-run; it is committed at the end.
6. **Report** one short block per wave:
   ```
   Wave 2 · 4 cards → 2 ready for you · 1 bounced · 1 blocked
     ✅ #12 PR #31 ready to merge
     🛑 #15 Blocked 🔐 missing STRIPE_TEST_KEY
   Next: wave 3 (2 cards)
   ```
   Cards that need the user get a line each. Bounced cards are a count.
7. **Halt** with a report when 3 waves in a row moved no card forward (every result `bounced`
   or `failed`), or the user says stop. Otherwise go to 1.

## Report at the end

Columns with counts, every `merge-ready` PR link (your merge queue), every Blocked card with
its owner, and the run log path. Then remove the lock (`rm -r .claude/factory/run.lock`) and
offer to commit the run log.

## What this session never does

Build, test, review or fix product code; merge a PR; edit the factory plugin. A lane that
fails is retried next wave from wherever its card landed.
