# productivity

Productivity skills for Claude Code. Skills that change how you work with Claude, rather than what Claude can perceive.

## Skills

| Skill | What it does |
|-------|--------------|
| `/teach` | Turns the current directory into a persistent teaching workspace. Claude interviews you for a mission, curates trusted sources, then delivers the topic as short, self-contained HTML lessons across many sessions. |
| `/grill-me` | A relentless interview that stress-tests a plan, design, or decision. Claude maps your thinking as a design tree and works it in rounds until nothing is silently assumed. |
| `/to-questionnaire` | Turns a decision you can't answer alone into a Markdown questionnaire for the person who can. Claude interviews you about the *send*, then writes the document. |
| `/ask` | Which skill do I need? Routes you to one skill across all aikit plugins, and says whether it is typed or automatic. |
| `/show-me` | Explains the current topic visually: pseudocode, call trees, file trees, diffs, Mermaid, or one focused HTML page. |
| `/unslop` | Rewrites prose to remove AI writing tells (em dashes, emoji headings, filler, hedging), then verifies only the wording changed. |
| `/humanizer` | Deeper rewrite of AI-sounding prose, organised by pattern (staging, rhythm by rule, inflation, formatting, chat leftovers, wrong reader), strongest tells first. Keeps every claim and adds none. |
| `/book-to-skill` | Converts a book or document (PDF, EPUB, DOCX, HTML, Markdown, text, RTF; MOBI/AZW via Calibre) into a new agent skill of its frameworks, principles and techniques, loaded on demand chapter by chapter. Needs Python 3.9+; better extractors are offered when missing. |
| `/wait-what` | The last answer didn't land: re-pitch it with context, short sentences, one idea each. |
| `/explain` | Explains a bug, issue or pending decision to whoever decides: how the feature works, the bug, one real case, what the fix changes, the options. |
| `/communication-style` | Applies the personal CD communication profile: conclusion first, evidence, recommendations and an eight-line default limit. Explicit activation for the current conversation; no automatic loading or config changes. |
| `/blindspot` | Adversarial check from the opposite DISC profile (I/S): at most three concrete adoption, tone, follow-through or pace risks in a decision, a message for non-developers, or a new project, each with a mitigation, plus a verdict. Typed. |
| `/fork-tab` | Forks this conversation into a new Orca tab with the full history; this tab stays as it is. Outside Orca it prints the `claude --resume … --fork-session` command. |
| `/fork-worktree` | Forks this conversation into a new Orca worktree and tab with the full history; the current worktree and tab stay as they are. Requires running inside Orca. |

> `grilling` and `humanizer` are model-invocable; all other skills here are typed
(`disable-model-invocation: true`). The `grilling` skill behind `/grill-me` can engage when
you ask to stress-test your thinking. `humanizer` can clean up prose inside another task;
this never authorizes external writes. Factory uses it for public item/PR text, not code
or internal verification reports.

## `/teach`

```
cd ~/learning/rust      # one workspace per topic
/teach ownership and borrowing
```

The workspace accumulates state, so you can close the session and pick it up weeks later:

| Path | Role |
|------|------|
| `MISSION.md` | Why you're learning this. Grounds every lesson. Claude interviews you if it's missing. |
| `RESOURCES.md` | Vetted sources, split into **Knowledge** (reading) and **Wisdom** (communities). |
| `lessons/*.html` | Numbered lessons — the primary teaching unit. Short, self-contained, styled. |
| `reference/*.html` | Cheat-sheets, algorithms, glossaries — the documents you actually return to. |
| `learning-records/*.md` | ADR-style notes on what you've demonstrably learned. Drives what gets taught next. |
| `assets/*` | Shared components, starting with a common stylesheet, so lessons look like one course. |
| `GLOSSARY.md` | The workspace's canonical vocabulary. |
| `NOTES.md` | Your stated teaching preferences. |

The pedagogy targets **storage strength** (long-term retention) over **fluency** (in-the-moment recall), via retrieval practice, spacing, and interleaving — picking each next lesson inside your zone of proximal development.

## `/grill-me`

```
/grill-me        # then describe the plan you want torn apart
```

Claude treats your plan as a **design tree** and asks the whole *frontier* — every decision whose prerequisites are already settled — through AskUserQuestion, with the recommended option first. Frontiers larger than four questions use multiple calls within the same round. You answer, the frontier moves outward, next round. Done when the frontier is empty.

Facts are Claude's job, decisions are yours: anything discoverable from the filesystem or tools gets dispatched to a sub-agent instead of being asked of you.

`/grill-me` is a thin entry point; the method lives in the `grilling` skill alongside it.

## `/to-questionnaire`

```
/to-questionnaire   # then say what you can't decide alone
```

Two short exchanges — who the recipient is, and what you need back from them — then Claude writes `to-questionnaire-<slug>.md` in the current directory: a discovery questionnaire ordered most-important-first, with answer stubs, aimed squarely at the gap between what the recipient knows and what you need.

## Requirements

None. All three are pure prompt skills — no binaries, no API keys.

## Install

```
/plugin marketplace add GrigorescuNicolae/aikit
/plugin install productivity@aikit
```

## Layout

```
productivity/
├─ .claude-plugin/plugin.json
├─ LICENSE-upstream       # upstream MIT notice for the vendored skills
└─ skills/
   ├─ teach/
   │  ├─ SKILL.md
   │  ├─ MISSION-FORMAT.md
   │  ├─ RESOURCES-FORMAT.md
   │  ├─ LEARNING-RECORD-FORMAT.md
   │  └─ GLOSSARY-FORMAT.md
   ├─ book-to-skill/      # SKILL.md + bundled extractor (scripts/, book_to_skill/, tools/)
   ├─ communication-style/SKILL.md
   ├─ blindspot/SKILL.md
   ├─ grill-me/SKILL.md   # user-invocable entry point
   ├─ grilling/SKILL.md   # the method
   └─ to-questionnaire/SKILL.md
```

## Credits

`/humanizer` is vendored from [blader/humanizer](https://github.com/blader/humanizer), MIT — see
[LICENSE-humanizer](LICENSE-humanizer). Locally adapted with an explicit approval boundary
for external writes and factory embedded prose use. Model-invocable. It overlaps
`/unslop` on purpose while the two are compared; keep one once that is settled.

`/book-to-skill` is vendored from [virgiliojr94/book-to-skill](https://github.com/virgiliojr94/book-to-skill), MIT — see
[LICENSE-book-to-skill](LICENSE-book-to-skill). Only the skill and its runtime are copied (no tests, docs or evals);
the one local change is a `${CLAUDE_PLUGIN_ROOT}` candidate so the extractor is found inside the installed plugin, and it is typed.

`communication-style` is a local skill based on the user-provided communication profile.
`blindspot` is a local skill: the opposite-profile (I/S) check for the same DC profile.

The original teaching and planning skills are vendored from [mattpocock/skills](https://github.com/mattpocock/skills) (`skills/productivity/`), MIT licensed — see [LICENSE-upstream](LICENSE-upstream). Write-ups: [teach](https://www.aihero.dev/skills-teach), [grill-me](https://www.aihero.dev/skills-grill-me), [to-questionnaire](https://www.aihero.dev/skills-to-questionnaire).

Changes made when packaging them as a plugin:

- **`teach` — explicit path roots.** Upstream referenced its format documents as `./MISSION-FORMAT.md`, which is ambiguous once the skill is installed under a plugin cache — Claude could resolve `./` against either root and write workspace files into the skill directory. Format docs are now addressed via `${CLAUDE_PLUGIN_ROOT}/skills/teach/`, and a **Where files go** section states plainly that the workspace is the current working directory.
- **`teach` — linked `GLOSSARY-FORMAT.md`.** Upstream ships the file but no longer links it from `SKILL.md`, so the glossary format was never reachable. The Reference Documents section now points at it.
- **`grill-me` — namespaced skill reference.** Upstream says `Call the Skill tool with "grilling"`. Plugin skills are addressed as `plugin:skill`, so it now calls `productivity:grilling`, with the bare name as a fallback.

- **`grilling` — structured questions.** Uses AskUserQuestion instead of formatted chat questions, with the recommended option first; preserves frontier-based rounds.

`to-questionnaire` is otherwise verbatim.
