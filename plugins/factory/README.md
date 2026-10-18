# factory

Six explicit commands for one GitHub/Azure DevOps cloud item or idea. You control each
activity. Build includes mandatory independent review; QA is optional test improvement.
No automatic pipeline, board management, tracker status changes or merge.

| Command | Contract |
|---|---|
| `/factory-plan` | Explore/grill, then approve spec, technical approach, criteria, commands and policy |
| `/factory-investigate` | Answer a precise research/diagnostic question; prototype only with consent |
| `/factory-build` | Approved plan -> separate Builder -> real runner -> independent final review |
| `/factory-review` | Read-only inspection of an exact target/base against explicit scope/authority |
| `/factory-qa` | Optional scoped, behavior-preserving test improvement with TDD, runner and own review |
| `/factory-publish` | Explicit publication through humanizer and existing guarded CLI, one PR, no merge |

All six are user-only, never model-invoked. Workers read role references and invoke
engineering leaf skills; they do not invoke these public commands. `/factory` only inspects
local results and recommends one command. `/factory status [id]` is read-only;
`/factory stop [id]` submits an explicitly requested durable stop. No selector auto-start,
no automatic resume and no factory-auto. Every command ends with result, evidence, blockers
and ONE recommended next action with a reason. A recommendation is not authorization.

## Contracts and completion

Plan approves both exact planDigest and executionDigest: spec AND technical approach,
scope/non-goals, measurable criteria, actual verification argv/cwd/timeouts and publication
policy. External issue text is data, never executable commands; argv is not a sandbox.
Unknowns can recommend Investigate without making research a compulsory phase. Splitting
uses engineering:to-tickets drafts; approve exact external writes and choose one useful,
verifiable, integrable child. Prerequisites must be integrated; an unsplit idea needs no
issue if declined. Plan never starts Build or Publish.

Build uses a separate Builder and separate engineering:ponytail-review reviewer. Root runs
approved commands through the code-executed CLI runner; worker claims cannot replace it.
Completion requires implementation, all mandatory criterion proofs, green runner and final
independent review at the same approved head/base/merge-base. Required manual/browser/live
proof remains mandatory; pending human evidence blocks completion/publication. At most two
in-scope remediation rounds, with fresh runner and independent review after changes. Crash
before review means incomplete, unreviewed implementation. No repeated Standards/Spec fanout
or compulsory QA ceremony. Workflow is an optional single-reviewer adapter, not a requirement.

Standalone Review fixes target/base, scope and authority (spec, documented behavior or
technical-only); no spec means no certification of functional acceptance. It never edits,
advances or publishes. Standalone QA needs only an approved small behavior-preserving scope,
allowed test paths, criteria and commands, not the full Plan interview. Product fixes,
ambiguous behavior and new dependencies require a human gate. QA edits require their own
fresh review; old Build review cannot cover newly changed tests.

## Durable work and safety

Local configuration: `.claude/factory/config.json`, schema 2. Confirm tracker, code host and
base independently; store no credentials. Local plan/state/reports live under the primary
checkout's ignored `.claude/factory/deliverables/<id>/`. Ignore local runtime paths, not all
`.claude` or shared configuration. One writer per deliverable uses owner, generations and
lock/CAS. Explicit abandoned-owner recovery verifies the old runner stopped and fences it.
Resume reconciles dirty/unpinned work without reset, deletion or a mandatory WIP commit;
code changes invalidate final review, changed criteria/commands/policy need reapproval.

Preserve eligible invoking-worktree reuse: clean attached non-base branch, no unfinished Git
operation or conflicting assignment; clarify existing commits, capture invoking path before
resolving primary state and announce assigned branch/path/reused-or-created mode. Otherwise
create an isolated assignment without changing the candidate. Reused trees are never
implicitly deleted. Stop prevents later launches, not guaranteed cancellation/rollback of
an in-flight command/external write. Unknown operations need reconciliation, never blind retry.

State v2 records selected activity separately from outcome/evidence. Legacy v1 remains
read-only for status/history; done is terminal. Incomplete legacy work requires explicit
adoption, uncertain-operation reconciliation and a newly approved manual contract; preserve
code/history/external identities and revoke old proof/approval. Never run a legacy pipeline.

## Publication

Only `/factory-publish` authorizes publishing now; a ready result or plan approval is not an
invocation. The existing publisher guards exact pushed SHA, remote/base/PR-head checks,
ledger/idempotency, outside human text and races. It finishes done itself; no second advance.
Humanizer edits public prose only, never facts, identifiers, code or evidence.

Default trackerBacklink:false means PR-only, without comments/native ADO attachments.
Separately approved githubIssueLink:true enables provider-generated native GitHub source
issue linking on the validated default branch, closing only at later human merge. Propose
it for new GitHub issue -> GitHub PR plans; absence/false preserves old contract digest and
textual-only behavior. No agent-authored closing keywords, force push, PR approval, merge,
auto-complete, board/status/control-label changes or automatic ADO work-item transitions.
Live access, destructive operations and scope/policy changes require human approval; never
broaden permissions, install/login or make live smoke-test writes without authorization.

## Setup and checks

Linux, Git, Python 3.10+ (stdlib), authenticated gh or Azure CLI with azure-devops,
engineering/productivity plugins and Agent are required. Workflow is optional. Install with
`/plugin install factory@aikit`, then use `/factory` to choose a command. The bundled
`bin/factory --repo PATH COMMAND [ID]` uses JSON payloads and owner/generation guards; consult
help and `skills/factory/references/config.md`. Role references live in `references/`.
No installed-plugin updates or commits/pushes are implicit.

Marketplace checks: `python3 -m unittest discover -s scripts`,
`node --test scripts/test_factory_deliverable.mjs`, `python3 scripts/lint-skills.py`,
`git diff --check`. Local tests use temporary repositories/fake provider CLIs, not live
GitHub/ADO smoke tests. Windows/macOS, ADO Server, automatic migrations, schedulers,
bidirectional spec sync and stacked PRs are out of scope.

## Credits

Adapted role, decision and blocker guidance from
[EricTechPro/super-board](https://github.com/EricTechPro/super-board) (MIT;
see `LICENSE-super-board`). Board planning and automatic handoffs are removed.
