# Writing standard

One format for everything factory writes: commits, PR bodies, tickets, comments.
Adapted from EricTechPro/super-board's `writing-standard.md` (MIT).

## Rules

- Use the plain-words rules at the bottom. `productivity:humanizer` is user-only;
  workers must not invoke it or reproduce it after a rejected invocation.
- One step per line. Never chain steps with arrows in Problem, Context or steps.
- Embed screenshots pinned to a commit sha:
  `![desktop](https://github.com/<o>/<r>/raw/<sha>/<path>)`. Never a branch URL (the branch
  is deleted after merge), never a public image host.
- No "Not verified" or "Next steps" section in a PR body: an unchecked AC with its one-line
  reason replaces both.
- Don't restate the ticket. Don't narrate ("I have successfully…").

## 1 · Commit

```
<emoji> [<type>] <scope>: <subject>

- <short bullet: what changed, what proves it>
Closes #<N>
```

Subject imperative, at most 72 characters. 1–4 bullets. `Closes #N` on the commit that
finishes a ticket, `Refs #N` on partial work. A rung-3 decision adds the `--- decision ---`
trailer (`references/decision-policy.md`).

| Emoji | Type | Use for |
|---|---|---|
| ✨ | `feat` | new behaviour |
| 🐛 | `fix` | bug fix |
| 🔧 | `chore` | tooling, config |
| ♻️ | `refactor` | same behaviour, better shape |
| 🧪 | `test` | tests only |
| ⚡ | `perf` | faster, same behaviour |
| 📝 | `docs` | docs only |
| 👷 | `ci` | CI pipelines |
| 💄 | `ui` | visual polish, screenshots |
| 🔒 | `security` | auth, secrets, hardening |
| ⏪ | `revert` | revert a commit |
| 🚧 | `wip` | partial work |

If the repo documents its own commit style (CONTRIBUTING, CLAUDE.md, AGENTS.md, or a
consistent `git log`), that style wins over this table.

## 2 · PR

**Title** in commit-subject format. **Body** = marker blocks in this order. A lane rewrites
only its own blocks with `factory-pr-body` (it refuses when the PR head moved since you read
it). `factory-pr-body --skeleton` prints an empty body with every marker.

| Block | Marker | Written by |
|---|---|---|
| Status | `<!-- fb:status -->` | every lane, rewritten on each exit |
| Problem | `<!-- fb:problem -->` | builder, from the ticket |
| Solution | `<!-- fb:solution -->` | builder, each rebuild |
| Acceptance criteria | `<!-- fb:ac -->` | builder writes; qa ticks with proof; reviewer unticks a disproved one |
| History | `<!-- fb:history -->` | every lane appends one row |
| Before \| After | `<!-- fb:visual -->` | qa, UI changes only |
| Risk | `<!-- fb:risk -->` | builder writes, reviewer adjusts |

**Status**, one GitHub alert line:

| State | Alert | Line |
|---|---|---|
| building, QA, review | `> [!NOTE]` | `⏳ In QA · round 1 · ✅ 0/2 AC · Closes #790 · head \`3f9c2a1\`` |
| reviewed | `> [!TIP]` | `✅ Ready for human merge · ✅ 2/2 AC · Closes #790 · head \`3f9c2a1\`` |
| blocked | `> [!WARNING]` | `🛑 Blocked · <reason> · needs <owner>` |

**Problem**: `- **Where:**` with lettered steps one per line, `- **Who:**`,
`- **What happened:**`, screenshot embedded for UI.

**Solution**: plain bullets, one change each. Docs consulted go last as
`- Docs: <url> — <the one fact it settled>`.

**Acceptance criteria**: a checklist with one proof line each. Unchecked means not verified,
and the proof line says why.

```
- [x] 12 MB file shows the size message in 1 s\
  ↳ `e2e/upload-size.spec.ts:14`
- [ ] No new errors after deploy\
  ↳ not verified: needs a deploy
```

**History**: time from `factory-pr-body --time`.

```
| Lane | Done | Time | Details |
|---|---|---|---|
| 🔨 builder | ✅ | Oct 2, 10:02 EEST | draft · `3f9c2a1` |
| 🔍 qa | ✅ v1 | Oct 2, 10:40 EEST | `docs/factory/runs/issue-790-qa-v1/` |
| 🧐 reviewer | ✅ merge-ready | Oct 2, 11:10 EEST | head `3f9c2a1` |
```

**Before | After**: two columns, one row per viewport, images pinned to the commit that holds them.

**Risk**: 🟢 Low · 🟡 Medium · 🔴 High, plus one line.

## 3 · Ticket

See `references/ticket-format.md`.

## 4 · Comment

```
[<role>] [<label>] <status-emoji> <status> · <round or short context>
Did: <what this lane did, one line>
✅ Done: <what passed or landed>
❌ Not done: <what failed or was skipped, and why>   (omit when nothing)
Next: <owner>
```

| Field | Values |
|---|---|
| role | `builder` · `qa` · `reviewer` · `orchestrator` |
| label | `blocker` · `issue` · `suggestion` · `nit` · `question` · `report` |
| status emoji | ✅ done · ❌ fail · ⏳ in progress · 🛑 blocked · ↩️ moved back · ⚠️ warning |
| Next | `builder` · `qa` · `reviewer` · the config's `owner_login` · `none` |

At most 8 lines of visible prose; evidence (command, sha, file:line) before adjectives.
Use a Markdown heading and bold labels separated by blank lines, not an aligned plain-text
form. Put long evidence in `<details>` with an `Evidence and checks` summary. Machine lines
(`Local tests:`, `blocked-by:`) remain plain text at the end and don't count. Screenshots go below.

**Blockers/human gates use `references/block-template.md` instead of the generic form above.**
The visible order is blocker, Recommendation, Why, Decision needed, Work preserved, Next.
A concrete recommendation and rationale are mandatory; listing options without a preferred
one is not enough. Proposing a change never authorizes implementing it. These are the
user-approved communication-style conventions; do not invoke the manual skill in workers.

**Review threads** start with the lane that owns the fix, then the label:
`[builder] [blocker] uses new Date(); replace with clock.now()`.

**Reviewer report**: ONE comment per PR, edited in place every round (find it by the
`<!-- factory-review:report -->` marker; post a new one only on the first round). Finding
ids R1, R2… never change; a new finding takes the next free id.

```
<!-- factory-review:report -->
[reviewer] [report] ❌ bounced · round 2
Did: re-checked R1–R2
✅ Done: R1 fixed `src/cart.py:12`
❌ Not done: R2 not fixed `src/cart.py:31`
Next: builder

| ID | Owner | Class | Where | Finding | Status |
|---|---|---|---|---|---|
| R1 | builder | Bug | `src/cart.py:12` | divides by zero on an empty cart | ✅ fixed |
| R2 | builder | Bug | `src/cart.py:31` | discount not clamped to 0–100 | ❌ not fixed |
```

Status words: `merge-ready` · `bounced` · `blocked` · `human-gated` · `unverified`.
Classes: Gap · Bug · Verification miss · Scope drift · Over-engineering.

## Plain-words rules

- Short sentences, one idea each. Plain words: "use", not "leverage".
- Cut filler: successfully, comprehensive, robust, seamless, in order to.
- Numbers over adjectives: "1.2 s", not "fast". Active voice.
- No em-dash chains, no rhetorical questions, no closing summary line.
