# Builder pre-flight

Before any Ready card goes to the Builder, a cheap agent with no worktree checks it. Two
lanes must never build the same thing, and nothing already on the base branch is built twice.

Adapted from EricTechPro/super-board's `run.md` → "Builder pre-flight" (MIT).

## Steps

1. Run once for the whole batch: `factory-preflight --config <config> --issues <N,M,…>`.
   Add `--files a,b` for a card whose body names no paths but whose files you can tell from it.
2. Judge each card: the script's verdict first, then its `candidates` (near-misses) by meaning.
3. Act on the outcome below, then return one verdict per card. Never drop a card silently.

| # | Question | The script catches | You add |
|---|---|---|---|
| 1 | Already done? | a merged PR closes `#N`; a merged PR or closed issue with the same fingerprint or title | a merged PR that delivers the same behaviour in other words |
| 2 | Already in progress? | an open PR on another branch closes `#N` or has the same title; a card in Building/QA/Review, or a lower-numbered Ready card, with the same title | the same feature in different words, not merely the same files |
| 3 | File overlap? | an open PR touches files the card names; a lower-numbered card in the batch names the same files | the same overlap with a Ready card in another batch |
| 4 | Unclear? | no `## Acceptance Criteria` bullets | acceptance criteria that contradict the current code (cite `file:line`) |
| 5 | Too big? | — | likely over `max_pr_lines` changed lines, or spans many areas (UI + API + DB + jobs) |

You may turn a `proceed` into a `hold` on evidence. You may turn a mechanical `hold` into
`proceed` only by naming why the match is a different feature. The card's own branch
(`issue-N-*`) is the card coming back, never its own duplicate.

**Two Ready cards that overlap each other, neither with an open PR, go one at a time.** The
lower number proceeds; only the other is sequenced with `blocked-by: <lower>`. Sequencing each
against the other parks both forever.

## Outcomes

| Verdict | Action | Block (`references/block-template.md`) |
|---|---|---|
| `proceed` | nothing; the Builder starts | — |
| `hold`, done | move to Blocked | 👯 · the merged PR or closed issue · `blocked-by: -` |
| `hold`, in progress | move to Blocked | 👯 · the open PR or card · `blocked-by: <the issue it closes>` |
| `hold`, unclear | move to Blocked | ❓ · the missing criterion, or the contradiction with `file:line` · `blocked-by: -` |
| `hold`, too big | move to Blocked | ❓ · "likely over N lines / spans <areas>"; suggest splitting with `engineering:to-tickets` · `blocked-by: -` |
| `sequence`, `blocked_by` not empty | move to Blocked | ⏳ · the overlapping PR and files · `blocked-by: <those issues>` |
| `sequence`, `blocked_by` empty | stays Ready, return column `Ready`; comment `⚠️ expected conflict with PR #P on <files>; the human merge will need a rebase` | — |

A card you could not check (a gh read failed) is `skipped`: leave it in Ready, it is retried
next wave. A failed read is never "nothing found".
