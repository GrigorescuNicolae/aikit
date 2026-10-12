# Ticket format

What a card's issue body should look like so a lane can build it without asking.
`/factory lint` checks it; `engineering:to-tickets` writes tickets close to it.
Adapted from EricTechPro/super-board's `ticket-format.md` (MIT).

```markdown
## Problem
<1–3 sentences: what is wrong or missing, from the user's side. No implementation plan.>

## Context
- **Where:** <page>, `<route>` or <module>
  - a. <step>
  - b. <step>
- **Who:** <who sees it>

## Fix
<the intended change in 1–3 lines>

## Acceptance Criteria
- [ ] <checkable outcome a test can assert>
- [ ] <checkable outcome>

## Risk
🟢 **Low** · <one line>

## Blocked by
- #<N> — <why>          (or exactly: - None.)
```

| Rule | Value |
|---|---|
| Title | `<emoji> [<kind>] <scope>: <what>`, at most 70 characters, e.g. `🐛 [bug] receipts: spinner never stops over 10 MB` |
| Type label | one of `bug`, `feature`, `qa` (and optionally `ux`, `refactor`, `tech-debt`, `tests`, `docs`); it picks the Builder's skills |
| Context | one step per line, never arrows; UI screenshots embedded, never linked |
| Acceptance Criteria | 2–5 checkable lines; never "works well" or "is fast" |
| Blocked by | `- #N — why` bullets, or a bare `- None.`; never "None, but #N first" |
| `Skills:` line | optional; replaces the label's skill row, e.g. `Skills: engineering:tdd` |
| Size | one card = one PR under `max_pr_lines` changed lines (default 400); bigger: split with `engineering:to-tickets` |
