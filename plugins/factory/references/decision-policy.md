# Decision policy for factory lanes

Lane agents run unattended. Nobody answers questions mid-run. When the issue forces a
judgment call it does not settle, the agent resolves it with the **decision ladder**
below and records the choice. It never blocks waiting on a person.

Adapted from EricTechPro/super-board's `decision-policy.md` (MIT).

## Never, inside a lane

- `AskUserQuestion`: there is no one to answer.
- `productivity:grilling`, `/grill-me`: their contract is to ask a person and wait.
  Ambiguous tickets are `/factory lint`'s job, before the run. Wanting grilling inside a
  lane is the signal to take the **human gate**.

## Skill routing (Builder)

A ticket declares what kind of work it is through its type label. Read it; do not re-derive
the skill set from the prose.

| Type label | Skills, in this order |
| --- | --- |
| `bug` | `engineering:diagnosing-bugs` → `engineering:tdd` |
| `feature` | `engineering:tdd` → `engineering:codebase-design` |
| `ux` | `engineering:tdd` |
| `refactor`, `tech-debt` | `engineering:codebase-design` → `engineering:tdd` |
| `tests` | `engineering:tdd` (no product code) |
| `docs` | none; **skip `tdd`**, there is no behaviour to pin |
| *(no type label)* | `engineering:tdd` |

Order matters: diagnose before writing the red test; implement the acceptance criteria with
TDD, consulting design vocabulary when the change names a new seam or module. Multiple type labels: first matching row, top to bottom.

**Always, on top of the row:**

- `engineering:ponytail`: once the problem is understood, before the first line of code.
- `engineering:verification-before-completion`: before the final commit, no exceptions.
- Independent Standards and Spec checks against the checkpoint merge-base/head: launched
  by the workflow, not through `engineering:code-review` inside a lane. Fix Standards
  findings; a Spec finding you cannot close in scope is a human gate.

**When the situation calls for it:** `engineering:to-tickets` never (that is lint's);
`engineering:codebase-design` when the change names a new module or seam.

**Precedence.** A `Skills:` line in the issue body replaces the row outright. The
always-list applies either way.

Invoke the available leaf skills with the Skill tool before writing code. A genuinely
missing name may be tried once without its namespace. An invocation explicitly forbidden
by the harness is not a missing name: never retry under an alias or reproduce the reserved
skill. If the ticket requires it, take the human gate. `implement` and `humanizer` remain
manual skills and are not part of automatic factory routing. Workers never spawn agents;
the workflow owns independent checks. Use codebase-design for vocabulary only, not its
optional multi-agent design exercise.

## Testing

- **Discipline** is `engineering:tdd`: seams, red then green, assertions on behaviour.
  Use seams already agreed in the ticket/spec. A new unsettled seam is a human gate;
  do not invent user approval or invoke an interactive interview in a worker.
- **Placement**: walk down and stop at the first rung that still reproduces the behaviour.
  (1) call the module directly: unit. (2) wire real collaborators: integration.
  (3) drive a browser: end-to-end. (4) needs a live third party: not a test; note the gap.
- **Mechanics**: use the test tools the repo already has (read `package.json`,
  `pyproject.toml`, the test folders). Never add a test framework. For a library or tool
  API you are unsure of, read its official docs for the installed version first.

A test counts only when it went **red for the right reason** against the unfixed code (a
timeout or a missing selector pins the harness, not the bug) and it would **survive a
refactor** that keeps the behaviour.

## Simplest solution first

If `engineering:ponytail` cannot be loaded, apply this and carry on:

1. Climb the ladder, stop at the first rung that holds: does it need to exist at all? →
   already in this codebase? → stdlib? → native platform feature? → an installed
   dependency? → one line? → only then the minimum code.
2. No new dependency, abstraction, config or file the acceptance criteria do not need.
3. Bug fix = root cause: one guard in the shared function beats one per caller.
4. Never cut validation, security, data-loss protection or accessibility to shrink a diff.
5. Mark a deliberate corner with `shortcut: <the limit>, <when to upgrade>`.

Ponytail picks how little to write. It never overrides an acceptance criterion, the red
test, or the decision ladder.

## The decision ladder

Stop at the first rung that answers the question.

```
  1  acceptance criteria    the issue body says which behaviour is correct
  2  repo precedent         an existing pattern in this codebase already does this
  3  smallest blast radius  neither settles it: least irreversible, smallest scope,
                            easiest to revert
  4  human gate             the fork is not yours to make: stop (below)
```

Rung 3 is a default, not a coin flip: fewer files, no new public surface, revertable by
dropping one commit. On a tie, take the option an existing test already constrains.

A fork settled at **rung 3** is recorded in the commit message after the bullets:

```
--- decision ---
question: reuse the request header key, or mint a server-side key per order?
chose: request header; the client already retries with a stable key
rung: 3 (blast radius: no schema change, revertable in one commit)
```

## Hard human gates

Stop, write the Block template (`references/block-template.md`, reason 🧑), move the card
to Blocked, leave the worktree and branch intact, and return `status: human-gate` when:

- the fix needs a production deploy or a destructive data change;
- the change touches auth, secrets, permissions, money, or moves data across a trust
  boundary, and the issue does not explicitly authorise it;
- the issue is unclear about what "fixed" means;
- the fix would break a public contract or a downstream consumer;
- `code-review`'s Spec axis says the diff does not implement the acceptance criteria and
  the gap cannot be closed in scope;
- you want `grilling` or any other skill that asks a person.

When the work so far is worth keeping, push it and say so in the Block comment.
