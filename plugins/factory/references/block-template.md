# Block template

`Blocked` is an exit ramp, not a workflow step. Any lane moving a card there writes this
comment on the issue and on the PR when one exists. Lead with the blocker, give one concrete
recommendation and the decision needed; keep long evidence collapsed.

Adapted from EricTechPro/super-board's `block-template.md` (MIT). The human-facing shape
uses the user-approved communication-style rules; workers do not invoke that manual skill.

```markdown
### [<role>] [blocker] Blocked: <one-line reason>

**Recommendation:** <one preferred action, and why it is the safest useful next step>.

**Why:** <the constraint that stops this ticket, 1–2 sentences>.

**Decision needed:** <the precise approval or action needed; name the owner>.

**Work preserved:** #<N> · PR #<P> (if any) · branch `<branch>` · commit `<sha>`.

<details>
<summary>Evidence and checks</summary>

- Reason tag: <emoji and class from the table>.
- <Command and relevant redacted output, or linked source/file:line>.
- <Checks passed, checks failed/skipped, and what remains unproved>.
- <Preserved worktree/uncommitted files and cleanup facts, when relevant>.

</details>

**Next:** <one concrete action after approval; return to the appropriate lane>.
blocked-by: <issue numbers, comma-separated, or "-">
```

`<role>` is builder, qa, reviewer or orchestrator. The title retains the machine-friendly
role/label prefix. Use real Markdown headings, bold field labels, links and inline code,
not an aligned plain-text form. Separate fields with blank lines so GitHub renders them
as separate paragraphs. Maximum eight lines of visible prose; evidence may be longer
inside details. Preserve all material facts without repeating the conclusion.

## Recommendation is required

Every human gate recommends ONE concrete action with its rationale. "Choose an approach",
"enable a capable runner" or a list of options is not a recommendation. Name the preferred
change, its tradeoff and exactly which approval is needed. A recommendation is not approval:
do not change the criteria, dependencies or safety gate until the person agrees.

If no safe action can be established, explicitly recommend keeping the card blocked and
name the one missing fact/access needed to choose safely. Do not invent certainty. Optional
alternatives are at most one short sentence, after the preferred action.

## The `blocked-by:` line

Last line, always present, outside details and code fences, read by `factory-plan`.
Do not bold it, rename it or turn it into a bullet.

- `blocked-by: 32, 91`: the card goes back to Ready on its own once both close.
- `blocked-by: -`: nothing on the board clears it; it waits for a person. Use it for every
  🔐, 🔑, 🧑, 🛡, ❓ and 🎨 block.

Numbers alone. Never `blocked-by: none, but #26 first`: the planner reads no blocker, a person
reads one, and the planner is the one that acts. The issue body's `## Blocked by` section
follows the same rule: `- #N — why` bullets, or exactly `- None.`

## Dropping a card

A card dropped on purpose uses the same readable shape with a `[<role>] [report] Dropped:`
heading and **Why dropped** instead of **Why**. Close with
`gh issue close <N> --reason "not planned"` and move to Done. Do not pretend it was completed.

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
