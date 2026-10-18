---
name: retro
disable-model-invocation: true
description: Retrospective over a session or recent work — find what the agent got wrong or had to be told twice, and turn each into an automated check, a written convention, or a navigation pointer so it does not happen again. Use at the end of a long session, after a review, or weekly over recent commits.
argument-hint: "[session [<id>] | pr <number> | week — omit for the current session]"
allowed-tools: ["Bash(git diff:*)", "Bash(git log:*)", "Bash(git status:*)", "Bash(git show:*)", "Bash(gh pr view:*)", "Bash(gh api:*)", "Read", "Glob", "Grep", "Edit", "Write", "AskUserQuestion"]
---

# Retro — Never Make the Same Correction Twice

A review reviews the system that produced the code, not just the code. Every
correction the user or a reviewer had to make is a candidate for a fix that lands
*before* the next time.

## 1. Collect evidence

By `$ARGUMENTS`:

- **empty / `session`** — this conversation: every place the user corrected, rejected,
  or re-explained something; every edit reverted; every failing check the agent hit
  more than once; every file it searched for before finding.
- **`session <id>`** or a description of a past session — read its log on this machine:
  `~/.claude/projects/<cwd with / replaced by ->/<id>.jsonl` (subagent logs sit in
  `<id>/subagents/`). If the user only describes it, list that directory by date and
  confirm which one. Look for the same signals as above: user corrections, tool results
  with `"is_error":true`, repeated commands, long searches.
- **`pr <number>`** — the PR's review comments plus its diff. On GitHub:
  `gh pr view <number> --comments` and `gh api repos/{owner}/{repo}/pulls/<number>/comments`.
  Elsewhere, ask the user to paste the comments.
- **`week`** — `git log --since="7 days ago"` for reverts, fix-up commits, and commit
  messages that say "fix review", plus the review comments of PRs merged that week if
  `gh` can reach them.

Keep only items with evidence — a quote, a `file:line`, a commit, a comment link. No
evidence, no finding.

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
