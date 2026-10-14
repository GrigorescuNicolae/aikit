# factory

A personal build → QA → review pipeline over a GitHub Project board. Put issues in **Ready**,
run `/factory run`, and come back to PRs that were built test-first, tested against their
acceptance criteria and reviewed independently. **It never merges**: you do.

```
Backlog → Ready → Building → QA → Review → (you merge) → Done
                     │         │      │
             factory-build  factory-qa  factory-review
```

| Skill | Kind | What it does |
|-------|------|--------------|
| `/factory` | typed | `onboard` · `lint` · `status` · `run [--low\|--high]` · `stop` |
| `factory-build` | automatic | Builder lane: worktree, skills routed by label, smallest test-first change, draft PR |
| `factory-qa` | automatic | Tester lane: one test per criterion, test-gap check, evidence, screenshots |
| `factory-review` | automatic | Reviewer lane: own hypotheses first, memory of prior findings, reruns QA's tests, adversarial truth-check, PR ready for you |

The lane skills are automatic only so the workflow's agents can load them; their descriptions
tell Claude never to use them on its own.

## How a run works

The session you type `/factory run` in is the orchestrator. Each wave it:

1. runs `factory-plan`: in-flight Review and QA cards first, then Ready cards whose
   `## Blocked by` issues are closed;
2. tidies the board: merged PRs → Done, unblocked cards → Ready, cards stranded in Building
   by a stopped run → Ready;
3. launches the `factory:factory-wave` workflow in the background: per card, a pre-flight
   (duplicate? in progress? overlapping files? unclear? too big?), a classifier that picks the
   model, then Build → QA → Review;
4. reports one short block, and repeats until no card can move.

A reviewed card stays in Review labelled `merge-ready`, its PR marked ready. Merge it when you
are happy; the next run moves it to Done. A card a lane cannot decide goes to Blocked with a
comment saying why, the evidence, and the steps to unblock it.

The Builder routes skills by the issue's type label: `bug` → `engineering:diagnosing-bugs` →
`tdd`; `feature` → `tdd` → `codebase-design`; always `ponytail` before code and
`verification-before-completion` before the commit. The workflow launches independent
Standards/Spec reviewers against the Builder checkpoint before publication, and again for
Review. The Reviewer adds the full `ponytail-review`; non-trivial diffs require independent
Code-grounder/Historian truth checks. Sensitive QA has its own independent test-gap auditor.

These are sibling workflow agents, never nested Agent calls inside a lane. Lanes prepare
an immutable checkpoint, then finalize using its independent reports. Missing results or a
moved head cannot become merge-ready. `implement` and `humanizer` remain manual skills.

## Prerequisites

- `gh` signed in with the `project` scope: `gh auth refresh -s project,read:project`.
- The `engineering` and `productivity` plugins (installed with this one as dependencies).
- Dynamic workflows on (`/config`).
- Python 3.10+ (stdlib only) for the commands below.

## Commands on the PATH

The plugin's `bin/` is on the Bash PATH while it is enabled. Each prints `--help`.

| Command | Does |
|---|---|
| `factory-board` | `items`, `status`, `move`, `add`, `ensure`, `create`, `list` on the board |
| `factory-plan` | the next wave: `cards`, `sweep`, `flag`, `stranded`, `merged` |
| `factory-preflight` | mechanical duplicate / overlap / clarity check; `--guide` prints the agent's rules |
| `factory-pr-body` | rewrite one marker block of a PR body, refusing when the head moved |

Logic lives in `lib/factory_core.py`, tested offline by `scripts/test_factory.py`.
Workflow control flow is tested against the actual script with a fake runtime:
`node --test scripts/test_factory_wave.mjs` from the marketplace root. This covers missing
checks, revision mismatches, confidence gates and checkpoint rechecks; it does not replace
a real runner smoke test or an end-to-end PR run.

## Install

```
/plugin install factory@aikit
```

Then, in a repo: `/factory onboard`.

## Credits

A trimmed port of [EricTechPro/super-board](https://github.com/EricTechPro/super-board)
(MIT, see `LICENSE-super-board`): the lanes, the pre-flight, the planner and `## Blocked by`
parser, the PR body blocks, the Block template and the adversarial brief. Left out on
purpose: the merge gate and auto-merge, database migrations, the Codex backend, the headless
runner, usage throttling, and the collect / ui-refine / visual / git-sync skills.
