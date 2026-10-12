---
name: factory
disable-model-invocation: true
description: Personal build → QA → review pipeline over a GitHub Project board. Cards in Ready are built test-first, tested, reviewed independently and left as PRs ready for a human merge; it never merges. Verbs onboard, lint, status, run, stop. Use when the user types /factory or asks to set up, check, run or stop the factory.
argument-hint: "[onboard | lint | status | run [--low|--high] | stop]"
---

# factory

A board-driven pipeline. Each card on the board is a GitHub issue. A run takes the cards in
**Ready** through three lanes, each its own agent:

```
Backlog → Ready → Building → QA → Review → (you merge) → Done
                     │         │      │
             factory-build  factory-qa  factory-review
```

The run **never merges**. A reviewed card stays in Review with the `merge-ready` label and a
PR marked ready; you merge it, and the next run moves it to Done. Anything a lane cannot
decide goes to **Blocked** with a structured comment saying who must do what.

## Verbs

`$ARGUMENTS` picks the verb. None given: ask which one, with `AskUserQuestion`.

| Verb | Read and follow |
|---|---|
| `onboard` | `${CLAUDE_PLUGIN_ROOT}/skills/factory/references/onboard.md` |
| `lint` | `${CLAUDE_PLUGIN_ROOT}/skills/factory/references/lint.md` |
| `status` | `${CLAUDE_PLUGIN_ROOT}/skills/factory/references/status.md` |
| `run`, `resume` | `${CLAUDE_PLUGIN_ROOT}/skills/factory/references/run.md` |
| `stop` | `${CLAUDE_PLUGIN_ROOT}/skills/factory/references/stop.md` |

Config: `<repo>/.claude/factory/config.json`, written by onboard. Format in
`${CLAUDE_PLUGIN_ROOT}/skills/factory/references/config.md`. Every verb except onboard stops with
"run `/factory onboard` first" when it is missing.

## The rule for this session

The session that runs a verb is the **orchestrator**, never a worker. It checks preconditions,
reads the board, launches waves, tidies cards between waves and reports. It does not build,
test, review or fix product code itself, and it does not edit the plugin's files mid-run. When
something goes wrong, report the symptom and ask: "I saw X. Want me to dig in, or stop the run?"

Commands the plugin puts on the PATH: `factory-board`, `factory-plan`, `factory-preflight`,
`factory-pr-body`. Each prints its usage with `--help`.

Output to the user may be in Romanian when they write in Romanian. Everything written to
GitHub (comments, PR bodies, commits) follows
`${CLAUDE_PLUGIN_ROOT}/references/writing-standard.md`.
