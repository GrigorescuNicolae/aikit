# /factory lint

Interactive. Clarify cards **before** a run, while the user can still answer: lane agents
cannot ask anything, so a vague card makes them guess.

1. `factory-board items`. Take every open issue in Backlog and Ready.
2. For each, read the body and comments and check it against
   `${CLAUDE_PLUGIN_ROOT}/references/ticket-format.md`:

   | Problem | What to do |
   |---|---|
   | no `## Acceptance Criteria`, or criteria a test cannot check ("works well", "is fast") | grill it (below) |
   | two valid readings of what "done" means | grill it |
   | likely over `max_pr_lines`, or spans UI + API + DB + jobs | offer to split it with `engineering:to-tickets` |
   | no `## Blocked by`, or "None, but #N" | ask what blocks it; write `- #N — why` or `- None.` |
   | no type label (`bug`, `feature`, `qa`) | propose one |
   | acceptance criteria contradict the current code | show the `file:line` and ask which is right |

3. **Grill** one card at a time: call the Skill tool with `productivity:grilling`, scoped to that
   one card. The goal is 2–5 checkable acceptance criteria and a settled reading.
4. **Write back** to GitHub only, with the user's OK on the new text: `gh issue edit N --body-file …`
   and labels. Never write local files for this.
5. **Split**: `engineering:to-tickets` on the card publishes the slices as new issues with
   `## Blocked by` edges. Close the original as not planned with a comment linking the slices,
   and put each slice on the board: `factory-board add <n> Backlog` (the user moves them to Ready).
6. Optionally move a card that is now clear from Backlog to Ready, when the user says so.

End with a table: card, what changed, now ready (yes / no, and why not).
