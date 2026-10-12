# Block template

`Blocked` is an exit ramp, not a workflow step. Any lane may move a card there. Every move
into Blocked writes this comment on the issue, and on the PR when one exists. A one-line
"needs creds" is not enough.

Adapted from EricTechPro/super-board's `block-template.md` (MIT).

```
[<role>] [blocker] 🛑 blocked · <reason emoji> <one-line reason>
Card:        #<N> <title>
PR:          #<P>   (omit when there is none)
Reason tag:  <emoji from the table>
Why blocked: <concrete, one line: the thing that is missing or wrong>
Evidence:    <the command and its output, a file:line, or the error; not a paraphrase>
Checked:     <what you verified before blocking, so nobody re-checks it; or "-">
What blocks: <the outside action that would change this>
Why I cannot decide: <the decision you refuse to make alone, in one line>
To unblock:  [ ] <step 1>
             [ ] <step 2>
Owner:       <who acts next: the config's owner_login, "repo admin"; never "someone">
Move back:   drag this card to Ready once the steps are done
blocked-by:  <issue numbers, comma-separated, or "-">
```

`<role>` is the lane writing it: `builder`, `qa`, `reviewer`, `orchestrator`. Lead with the
fact, show the evidence, name the owner. No narration of what was tried in what order.

## The `blocked-by:` line

Last line, always present, read by `factory-plan`.

- `blocked-by: 32, 91`: the card goes back to Ready on its own once both close.
- `blocked-by: -`: nothing on the board clears it; it waits for a person. Use it for every
  🔐, 🔑, 🧑, 🛡, ❓ and 🎨 block.

Numbers alone. Never `blocked-by: none, but #26 first`: the planner reads no blocker, a person
reads one, and the planner is the one that acts. The issue body's `## Blocked by` section
follows the same rule: `- #N — why` bullets, or exactly `- None.`

## Dropping a card

A card dropped on purpose uses the same template with the header
`[<role>] [report] 🤷 dropped · <reason>`, `Why dropped` instead of `Why blocked`, is closed
with `gh issue close <N> --reason "not planned"`, and moves to Done.

## Reason tags

| Emoji | Class | Examples |
|---|---|---|
| 🔐 | Credentials | missing API key, no test login |
| 🔑 | Permissions | gh scope denied, write access missing |
| ❓ | Ambiguity | two valid readings, AC contradicts the code, too big for one PR |
| 🛡 | Safety | destructive change, truth-check below threshold |
| 🧑 | Human decision | auth, money, public contract, design choice |
| 🤷 | Out of scope | wrong project, deferred |
| 🎨 | Pure design | no measurable AC |
| 👯 | Duplicate | pre-flight: already merged, or being built elsewhere |
| ⏳ | Sequenced | pre-flight: an open PR touches the same files |
| 🔁 | Rebuild cap | the same failure `rebuild_cap` times in a row |
