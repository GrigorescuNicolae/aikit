---
name: ask
disable-model-invocation: true
description: Point me at the right skill for what I'm doing. Use when unsure which command to run, when new to the aikit plugins, or to see what is available end to end.
argument-hint: "[what you're trying to do — free text; omit to be asked]"
allowed-tools: ["AskUserQuestion", "Read", "Glob"]
---

# Ask — Which Skill Do I Need?

Route the user to the right skill. Answer with **one recommendation**, a one-line
reason, and at most two alternatives. Do not dump the whole table unless they ask
for the overview.

## How to answer

1. If `$ARGUMENTS` describes a situation, match it below and recommend.
2. If `$ARGUMENTS` is empty, ask **one** `AskUserQuestion`: where are they — *understanding
   something*, *planning it*, *explaining it*, *writing it*, or *looking back*? Then
   recommend from that branch.
3. If nothing fits, say so plainly and suggest the closest thing, or plain
   conversation. Not every task needs a skill.
4. State whether the recommendation is **typed** or **automatic** (below) — this is
   the single most common source of confusion.
5. If the recommended skill's plugin is not installed, say which one to install:
   `/plugin install <plugin>@aikit`.

## Typed vs automatic

- **Typed** — you type the slash command. Almost everything here. It will not fire on its own.
- **Automatic** — `grilling`, `diagnosing-bugs`, `prototype`, `tdd`, `codebase-design`, `code-review`,
  `ponytail`, `ponytail-review`, `verification-before-completion`, `to-tickets`, `humanizer`, `pr`, `research`, `wizard`. They engage on their own
  when the work matches. You *can* still name one to force it. Automatic drafting/editing
  never authorizes tracker writes or publication. All six factory commands are typed only;
  internal workers use role references and engineering leaf skills, not public factory skills.

---

## Understanding

| Situation | Skill | Plugin |
|---|---|---|
| "What's in this video/recording?" | `/watch` | media |
| "Wait, what?" — the last answer didn't land, re-pitch it plainly | `/wait-what` | productivity |
| Explain a bug or a pending decision: feature, bug, a real case, what the fix changes, options | `/explain` | productivity |
| "Too much text, show me" — the current topic as call trees, file trees, diffs, Mermaid, or an HTML page | `/show-me` | productivity |
| Learn a topic properly, over many sessions | `/teach` | productivity |
| Turn a book or document into a reusable skill of its frameworks and techniques | `/book-to-skill` | productivity |
| "Something's broken — why?" A bug, a failure, a slowdown | `diagnosing-bugs` *(automatic)* | engineering |
| Research a question against primary sources, findings saved as cited Markdown by a background agent | `research` *(automatic)* | engineering |

## Planning

| Situation | Skill | Plugin |
|---|---|---|
| Loose idea or plan, want it stress-tested | `/grill-me` | productivity |
| Open decisions to settle mid-task, no command typed | `grilling` *(automatic)* | productivity |
| A decision only someone else can answer — send them a questionnaire | `/to-questionnaire` | productivity |
| Unsure whether a state model feels right, or what a UI should look like — build a throwaway to find out | `prototype` *(automatic)* | engineering |
| The plan is settled in conversation — write it up as a spec issue | `/to-spec` | engineering |
| Split a plan into independently useful/integrable slices with blockers; approve mapping and writes, or return factory drafts | `to-tickets` *(automatic or typed)* | engineering |

## Writing code

| Situation | Skill | Plugin |
|---|---|---|
| Implement a spec or a ticket end to end, test-first at agreed seams | `/implement` | engineering |
| Implement a whole spec and its tickets on one integration branch, parallel subagents per ticket | `/implement-spec` | engineering |
| Find shallow modules worth deepening, as a visual HTML report, then grill the one you pick | `/improve-codebase-architecture` | engineering |
| Build a feature or fix a bug test-first, red → green | `tdd` *(automatic)* | engineering |
| Write or fix code with the smallest complete change: reuse, stdlib, no unrequested abstractions | `ponytail` *(automatic)* | engineering |
| Design or deepen a module's interface, decide where a seam goes | `codebase-design` *(automatic)* | engineering |
| Review a diff, branch or PR: correctness, safety, load, missing tests, what to cut | `ponytail-review` *(automatic)* | engineering |
| Review a branch against the repo's coding standards and the originating issue, side by side | `code-review` *(automatic)* | engineering |
| About to say "done" or "tests pass": prove it with a fresh run first | `verification-before-completion` *(automatic)* | engineering |
| Audit a whole repo or folder the same way, ranked report, changes nothing | `/ponytail-audit` | engineering |
| List the deliberate `shortcut:` comments as a debt ledger | `/ponytail-debt` | engineering |

## Shipping

| Situation | Skill | Plugin |
|---|---|---|
| Inspect local factory results and recommend one command; status or explicit stop, never auto-start | `/factory` *(typed)* | factory |
| Explore/grill a requirement; approve spec, approach, criteria, commands and policy | `/factory-plan` *(typed)* | factory |
| Answer a precise research/diagnostic question; prototype only with consent, no implementation | `/factory-investigate` *(typed)* | factory |
| Implement an approved plan with separate Builder, real runner and mandatory independent review | `/factory-build` *(typed)* | factory |
| Read-only independent review of exact target/base and scope/spec authority; no fixes or publication | `/factory-review` *(typed)* | factory |
| Optionally improve tests in a small approved scope, TDD plus runner and own independent review | `/factory-qa` *(typed)* | factory |
| Write a PR body: visual summary, before/after evidence, merge danger | `pr` *(automatic)* | engineering |
| Steps only a human can do (dashboards, credentials, CI secrets, a cutover) — generate an interactive bash wizard | `wizard` *(automatic)* | engineering |
| Explicitly publish current complete evidence through humanizer and guarded CLI, no merge | `/factory-publish` *(typed)* | factory |

## Explaining with a diagram

| Situation | Skill | Plugin |
|---|---|---|
| The diagram lives in Markdown (README, PR, wiki, docs) | `/mermaid` | diagrams |
| A polished standalone PNG/SVG, dense layout, brand icons | `/d2` | diagrams |

Both share one house style, so pick by **surface**, not taste. `/show-me` is for
understanding something *now*; `/mermaid` and `/d2` produce a diagram that is kept.

## Writing

| Situation | Skill | Plugin |
|---|---|---|
| Prose reads as AI-generated — em dashes, emoji, bold everywhere | `/unslop` | productivity |
| Rewrite AI-sounding prose by pattern without adding/dropping facts; embedded item/PR cleanup never grants write approval | `humanizer` *(automatic or typed)* | productivity |
| The app's screens explain too much: cut useless UI text, shorten labels, toasts, empty states (list first, then apply) | `/ui-text-fix` | ui |

`/unslop` is a wording pass, not a review: it rewrites prose in place and verifies
that tables, tags and code came out unchanged. It is English-first — on other
languages it applies only the structural rules and reports which ones it skipped.

## Looking back

| Situation | Skill | Plugin |
|---|---|---|
| Turn this session's corrections or a PR's review comments into checks, conventions, `CLAUDE.md` pointers | `/retro` | engineering |

## Meta

| Situation | Skill | Plugin |
|---|---|---|
| Apply the personal communication profile: concise, conclusion first, evidence-backed recommendations | `/communication-style` | productivity |
| Check a decision, a message for non-developers, or a new project for the blind spots of a DC profile: adoption, tone, follow-through | `/blindspot` | productivity |
| Branch this conversation into a new Orca tab, keep this one as it is | `/fork-tab` | productivity |
| Branch this conversation into a new Orca worktree + tab, keep this one as it is | `/fork-worktree` | productivity |
| Nothing here fits — is there a public skill for it? | `find-skills` (installed separately, not part of aikit) | — |

---

## Rules

- **Recommend one thing.** A list of eight options is the problem this skill exists
  to solve.
- **Say typed or automatic** every time.
- **"No skill needed" is a valid answer.** Say it when it's true.
- **Keep this file current.** It hardcodes the catalogue, so adding or renaming a
  skill anywhere in aikit means editing this table in the same change —
  `scripts/lint-skills.py` fails until you do. A stale router is worse than no router.
