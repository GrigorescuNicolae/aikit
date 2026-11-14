---
name: retro
disable-model-invocation: true
description: Retrospective over a session or recent work — find what the agent got wrong or had to be told twice, and turn each into an automated check, a written convention, or a navigation pointer so it does not happen again. Use at the end of a long session, after a review, or weekly over recent commits.
argument-hint: "[session [<id>] | pr <number> | week — omit for the current session]"
allowed-tools: ["Bash(git diff:*)", "Bash(git log:*)", "Bash(git status:*)", "Bash(git show:*)", "Bash(gh pr view:*)", "Bash(gh api:*)", "Bash(python3:*)", "Read", "Glob", "Grep", "Edit", "Write", "AskUserQuestion"]
---

# Retro — Never Make the Same Correction Twice

A review reviews the system that produced the code, not just the code. Every
correction the user or a reviewer had to make is a candidate for a fix that lands
*before* the next time.

## 1. Collect evidence

By `$ARGUMENTS`. Use the deterministic collector for everything except the current
in-memory conversation:

- **empty / `session`** — this conversation: corrections, reverts, repeated failures,
  long searches. Collect directly; no script can see it.
- **`session <id>`** — `python3 "${CLAUDE_PLUGIN_ROOT}/skills/retro/scripts/retro_collect.py" session --id <id>`
  (`--list` to pick an id; reads `.jsonl` + subagents).
- **`pr <number>`** — `python3 "${CLAUDE_PLUGIN_ROOT}/skills/retro/scripts/retro_collect.py" pr <number>`
- **`week`** — `python3 "${CLAUDE_PLUGIN_ROOT}/skills/retro/scripts/retro_collect.py" week [--since ...] [--limit N]`
  (no session/tool data; Tool economy/Navigation need `session`)

Keep only items with evidence. No evidence, no finding.

## 2. Classify each finding — cheapest enforcement wins

| Bucket | When | Lands in |
|---|---|---|
| **Automated check** | Syntactically detectable, no judgment | the project's linter/formatter config, a Semgrep rule, a test, or a pre-commit / Claude Code hook |
| **Convention** | Needs judgment, recurs across files | the repo's conventions doc (`CONTRIBUTING.md`, `coding-standards.md`, or whatever it already uses) |
| **Navigation pointer** | The agent searched long for something it should have found at once | the repo's `CLAUDE.md` — one line: where it lives |
| **Tool economy** | A tool call pattern wasted tokens or round-trips | the skill or `CLAUDE.md` line that caused it |
| **Bloat** | A steering file or skill that is long, duplicated, or ignored | trim it |
| **No-op** | A steering instruction that did not change what the agent did | delete it |

Prefer the higher row. A rule a tool enforces beats a sentence a model may skip.
Before proposing a convention, check it isn't already written down; if it is and was
still violated, the answer is a check, not a louder sentence.

## 3. Propose, then apply

Present one table — `# | Bucket | Evidence | Proposed change | Target file` — then ask
with a single `AskUserQuestion` (multiSelect) which to apply.

- **Repo-local targets** (linter config, conventions doc, `CLAUDE.md`, tests): apply the
  approved ones with `Edit`/`Write`.
- **Plugin targets** (a skill from an installed plugin): don't edit the plugin cache
  under `~/.claude/plugins/`. Print the exact diff for the plugin's source repo so the
  change survives the next update.

## Rules

- Answer in the language of the conversation; this file stays English.
- One line per rule you add. A convention that needs a paragraph is a design problem.
- Don't re-raise what an earlier retro already added — grep the targets first.
- An empty retro is a valid result. Say so and stop.
