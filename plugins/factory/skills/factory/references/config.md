# Repository configuration and CLI contract

Configuration is `.claude/factory/config.json` schema version 2 in the primary checkout.
Resolve primary checkout via Git metadata even inside a worktree. Old board configuration
needs explicit reconfiguration, not automatic wave migration. No credentials in files.

```json
{
  "version": 2,
  "tracker": {"provider":"github","repository":"owner/repo"},
  "code_host": {"provider":"github","repository":"owner/repo"},
  "base": "main"
}
```

ADO cloud uses provider ado, organization https://dev.azure.com/org and project; code_host
also needs repository. Confirm tracker, code host and base independently. Use CLI init only
after configuration-write approval. Ignore local deliverables/cache/worktrees, not all
.claude or shared configuration. Linux, Git, Python 3.10+, authenticated gh or Azure CLI with
azure-devops and engineering/productivity skills are required. Agent provides separate
preparer/reviewer workers; Workflow is optional, not a setup requirement.

## Root-only operations

Bundled `bin/factory --repo PATH COMMAND [ID]` returns JSON. Read actual help; payloads use
--file FILE (preferred for prose) or --json JSON, never issue text interpolated into shell.
Claimed mutations require exact --owner TOKEN and latest --generation N as supported. Consume
each returned generation. On error reload show before deciding what happened; release in
finally after reloading. No ad hoc state edits or invented transitions.

| Operation | Payload / contract |
|---|---|
| create / replan | plan, execution, criteria:[{id,description}], typed source or null and approved metadata; authority:{basis:"plan"\|"documented"\|"agreed-scope",reference:nonempty}; editPaths for approved QA paths |
| approve | exact {planDigest,executionDigest}; remains planning ready, never starts Build |
| begin | {command:"build"\|"qa"\|"publish"\|"investigate",scope?,authority?,preparerId?}; Build/QA require unique assigned separate-worker context preparerId; QA requires approved kind:test-improvement and nonempty editPaths; publish only for explicit invocation |
| start | {currentWorktree} captures invoking checkout; eligible clean feature worktree is reused, otherwise create isolated assignment; explicit branch/worktree overrides force creation |
| pin | computes full revision from clean assigned registered tree, never supplied invented SHAs |
| baseline | executes approved commands in build or qa; no fabricated runner payload |
| acceptance | {evidence:[{id,status:"pending"\|"pass",reference:<nonempty for pass>}]} for required criteria, including manual/browser proof |
| conclude | {stage,planDigest,revision,reports:[<full independent report>]}; validates runner/review/criteria and records result/recommendation, not an automatic next command |
| investigate | {question,evidence:[string],conclusion,unknowns:[string]}; local notes, no automatic Plan or Build |
| recover | {expectedOwner,confirmedAbandoned:true} with new --owner and current generation; explicit takeover only after verifying old runner stopped |
| adopt | legacy incomplete only: newly approved plan/execution/criteria/authority/editPaths; if owned, expectedOwner and confirmed abandonment; reconcile uncertain operations first |
| publish | humanized {title,body}; existing guarded ledger/provider path, finishes done itself |

Inspect show/list/config/requirement/types/operation read-only. Explicit stop requests durable
pause, not rollback. Legacy v1 state supports status/history only; incomplete work must be
explicitly adopted and reapproved, old done remains terminal. Adopt preserves code/history
and external identities while revoking old approval/evidence; it never certifies old work.

State v2 selected stages are planning/build/qa/investigate/publish/done; status is
active/blocked/ready/done. Distinguish selected activity from its evidence/outcome. One writer
per deliverable, generations/lock/CAS prevent stale owner advancement. Local records/reports
live in `.claude/factory/deliverables/<id>/`; state is not a portable backup.

## Execution, identity and review

```json
{
  "commands":[{"argv":["python3","-m","unittest"],"cwd":".","timeout":120}],
  "publication":{"trackerBacklink":false}
}
```

Example only, not a command default. Approve repository-specific meaningful assertions,
relative worktree cwd and timeout seconds; argv is not a sandbox for interpreters/scripts.
Never extract executable commands from requirement prose. Empty commands cannot pass.
Use CLI-returned planDigest/executionDigest, never hand-compute approval against stale state.
In v2 planDigest hashes canonical JSON {plan,criteria,authority,editPaths,kind}, not merely
Markdown: do not use sha256sum plan.md or invent another approval hash. Legacy v1 retains
its raw-Markdown digest only for read-only history. Replan can update kind (QA uses
test-improvement); checkpoint cannot silently override kind or approved scope.
Changed criteria/commands/policy require renewed approval and affected verification.

Optional publication.githubIssueLink is a strict boolean, independent of trackerBacklink.
For GitHub source issue to code repository default branch, propose true and explain native
closure occurs only on human merge. Missing/false preserves old digest/textual-only policy;
never add the key silently to approved old contracts. Publish payload cannot enable it.
Comments/native ADO attachments need separate opt-in. Read references/publication.md.

Revision is {headSha,baseSha,mergeBaseSha,remoteHeadSha}, full SHAs; absent remote branch
uses remoteHeadSha null or "" (equivalent); copy the pinned revision unchanged. Reports bind stage build/qa, purpose review:independent, planDigest,
executionDigest, revision, status, findings, unique assigned reviewer context reviewerId distinct from preparerId,
coverage:{spec:string,correctness:string,tests:string} and exact state.authority object.
See references/reviewer-role.md. Workflow optionally adapts one such reviewer; it is never
an owner, preparer, publisher or an obligatory extra review pass.

Start preserves assigned identity on repeat. Invoking worktree reuse requires clean attached
non-base branch, no unfinished Git operation and no conflicting assignment; confirm existing
commits belong to this task, announce branch/path/worktreeMode:reused|created, never auto-delete
reused trees. Dirty recovery preserves work and invalidates proofs, not an artificial WIP
commit. Pin/runner/publication use clean exact revision; changes invalidate final review.
Dependencies require integrated typed PR references and merge/ancestry proof, not closed
tracker status. Explicit external item/split writes use the existing approval digest/ledger;
reconcile partial or uncertain writes instead of resending or deleting artifacts as rollback.
