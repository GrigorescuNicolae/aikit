# factory

Choose one GitHub or Azure DevOps cloud item, or describe an idea. Approve its specification
and technical approach, then let Build → QA → Review produce one final PR. No board
management, tracker status changes, automatic merge or stacked PRs.

| Skill | Kind | Purpose |
|---|---|---|
| `/factory` | typed | Item/idea planning, approved split and selection, `resume`, `status`, `stop` |
| `factory-build` | factory-only | Root-assigned test-first preparation/remediation in a dedicated worktree |
| `factory-qa` | factory-only | Root-assigned criterion proof and red-first gap tests, with separate manual evidence |
| `factory-review` | checks-only | Read-only independent final check guidance, no separate Review preparer |

The lane skills are model-invocable for assigned factory workers, never ad-hoc activation.
The interactive root uses AskUserQuestion for planning/human gates and never writes lane
code. It invokes deterministic CLI operations directly through Bash and uses Agent for
Build/QA preparation only. `workflows/factory-deliverable.js` runs independent stage checks;
workers never spawn agents or interview users. No control/publisher/finalize agents.

## Use

```text
/factory <item URL/ID or idea>
/factory
/factory resume [id]
/factory status [id]
/factory stop [id]
```

Without arguments, choose an item, idea or local deliverable. Unknown bugs are diagnosed
before a solution. Research is automatic; prototypes require agreement. Approve the spec,
acceptance criteria, technical approach and exact plan/execution digests before implementation.
The execution contract declares verification argv, relative cwd and timeout, plus publication
policy (`trackerBacklink:false` by default). GitHub issue → GitHub PR plans propose
`githubIssueLink:true`: the provider generates the native relation, closing the issue only
on later human merge into the verified default branch. Comments remain independently off.
Changing commands/policy revokes approval; old contracts without the new option retain
their digest and textual-only behavior.
No executable commands are inferred from issue text; argv is not a sandbox for scripts.

Splitting is interactive: approve the parent, additive coordination text preserving the
original requirement, children and project-supported native dependency/type mapping before
writes. Select ONE child explicitly. Prerequisites must be integrated before dependent
implementation. An unsplit idea can proceed without a ticket if you decline one.

## Safety and durable state

Configuration: `.claude/factory/config.json`, schema version 2; confirm tracker identity,
code-host repository and base independently. GitHub uses `gh`; ADO uses Azure CLI plus the
`azure-devops` extension. No credentials are stored by factory. Old board configuration
requires reconfiguration; old waves cannot be resumed or automatically migrated. Existing
external boards/items/PRs and historical worktrees are not deleted.

Ignored local state in the primary checkout:
`.claude/factory/deliverables/<id>/plan.md`, `state.json` and reports. Resolve from Git
metadata even inside a worktree; ignore local state/cache/worktrees, not all `.claude` or
shared configuration. Atomic validated writes use generations, identifiable per-deliverable
locks and reports keyed to approved plan digest, role and full head/base/merge-base SHAs.
Several independent deliverables can coexist with separate worktrees/locks. `start` first
checks the invoking linked checkout: clean, attached non-base branch, no unfinished Git
operation and no other deliverable assignment. It reuses an eligible tree, otherwise creates
an isolated one without changing the candidate. Root asks before including commits of
unclear purpose, then announces the selected branch/path and `worktreeMode:reused|created`.
Reused worktrees are never automatically deleted. Use `currentWorktree` to preserve the
invoking path when CLI calls use the main checkout; explicit branch/path overrides retain
create-new behavior.

Root claims one session owner and uses each returned generation, releasing in finally on
success or failure after reloading state. Resume validates approval, requirement snapshot
and Git identity; tracker status alone is not spec drift. Dirty edits/new unpinned commits
in the same owned tree are preserved and route to Build recovery with proofs invalidated;
no artificial WIP commit is required. Ambiguous identity/conflicts need a human gate.
Pin/checks/publish require a clean exact revision. Status is read-only. Stop prevents later
launches without promising cancellation/rollback of an in-flight command or external write.
Unknown outcomes need reconciliation. Terminal `done` never relaunches; state is not a backup.

The root loop is claim/resume/start, Build preparation, pin/checks/conclude, QA preparation,
pin/baseline/checks/conclude, Review checks/conclude, humanizer/publish/release. The CLI
computes pinned SHAs and runs approved baseline commands with durable output/exit evidence.
QA's workflow runs only the risk-required auditor; manual/UI proof remains separate. Empty
commands cannot pass implicitly. Build and Review keep Standards/Spec separate; risk-required
Review truth roles must each meet confidence 70. Unknown risk takes the conservative path.

Root follows persisted `conclude.decision.outcome` (pass/blocked/remediate). Human > Code >
Verification; Code routes to Build, Build-origin Verification stays Build, other Verification
goes to QA. Reviewers never fix their findings. Maximum two remediation rounds debit the
originating stage across resume. Missing/stale evidence fails closed; insufficient data
blocks for evidence without an automatic code retry. Reuse only exact accepted identities,
preserving independence. Human gates return immediately with evidence/recommendation;
approved steps do not require repeated interviews.

Push and PR happen only after all checks and explicit publication authorization. Local
checkpoint commits are allowed earlier; a later code/test/evidence commit needs fresh
checks. Publication verifies local and remote/PR head, pushes normally, reconciles retries
and stops on races/unknown outcomes. No force push, PR approval/merge, auto-complete,
agent-authored closing keywords, board/status/control-label writes; ADO automatic work-item transitions
are explicitly disabled. Root humanizes title/body, then calls guarded CLI `publish`, which
already advances to done (no second advance). Default PR-only policy permits textual item
references but no tracker comments or native ADO attachments; backlinks require explicit
approval. Item/PR prose uses `productivity:humanizer`; internal reports/code do not.
`engineering:to-tickets` drafts splits without independently publishing them.

## Prerequisites and CLI

Linux, Git, Python 3.10+ (stdlib only), authenticated `gh` or Azure CLI + `azure-devops`,
engineering/productivity plugins and the Workflow tool. Setup detects and asks you to
confirm minimal config; it never silently installs/authenticates or broadens permissions.

The bundled `bin/factory` takes `--repo PATH COMMAND [ID]`, JSON payloads through
`--json JSON` or `--file FILE`, and generation guards through `--generation N`; output is
JSON. Consult its help and `skills/factory/references/config.md` for payloads. `start` creates
the assigned tree, `pin` computes SHAs, `baseline` runs approved commands and `conclude`
validates full independent reports and transitions atomically. The checks-only workflow takes
`{repo,deliverableId,stage,checkpoint:<full state>,tier?}` and returns
`{stage,planDigest,revision,reports}`. No board CLI or workflow-owned lifecycle.

## Verification

From the marketplace root: `python3 scripts/lint-skills.py`,
`python3 -m unittest discover -s scripts -p 'test_factory*.py'`,
`node --test scripts/test_factory_deliverable.mjs`, and `git diff --check`.
Local tests use fake provider CLIs and temporary Git repositories. They are not real
GitHub/ADO smoke tests. Live item/split/PR smoke tests require separate authorization and
are reported separately; no automatic install, login or external test writes.

## Install

```text
/plugin install factory@aikit
```

Then `/factory` in a repository. Linux only is validated; ADO Server, Windows/macOS,
automatic migration, schedulers, bidirectional spec sync and stacked PRs are out of scope.

## Credits

Adapted lane, decision, blocker and adversarial-review guidance from
[EricTechPro/super-board](https://github.com/EricTechPro/super-board) (MIT;
see `LICENSE-super-board`). The board planner and automatic status handoffs are removed.
