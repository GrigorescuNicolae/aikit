# /factory status

Read-only. Never moves a card.

1. `factory-board items` and `factory-plan`.
2. Print, in order:
   - one line per column with its count: Backlog, Ready, Building, QA, Review, Blocked, Done;
   - **waiting for you**: Review cards labelled `merge-ready`, each with its PR link;
   - **Blocked**: each card with its reason tag and the **Recommendation** / **Decision needed** fields of its latest
     `[… ] [blocker]` comment (`gh issue view N --comments`); accept legacy `To unblock:`
     fields for older comments;
   - **next wave**: the numbers in the plan's `cards`, plus anything in `sweep`, `stranded`,
     `merged` or `flag` and what the run would do with it;
   - whether a run is going: `.claude/factory/run.lock` exists (show its start time).
3. Keep it to one screen. Links, not prose.
