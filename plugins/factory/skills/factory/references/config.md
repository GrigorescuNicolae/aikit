# Repository configuration

Main checkout: `.claude/factory/config.json`, schema version 2. Reject version 1 with a
reconfiguration message; no silent board migration.

```json
{
  "version": 2,
  "tracker": {"provider": "github", "repository": "owner/repo"},
  "code_host": {"provider": "github", "repository": "owner/repo"},
  "base": "main"
}
```

ADO cloud provider objects use `provider:"ado"`, `organization:"https://dev.azure.com/org"`,
`project:"Project"`; `code_host` also requires `repository`. Confirm tracker and code host
separately, plus target base. Never store credentials in config, plans, payloads or reports.
Use bundled `bin/factory --repo PATH init` with confirmed JSON. Config may be shared after
review; ignore only local deliverables/cache/worktrees, never all `.claude/` or shared config.
Resolve primary checkout through Git metadata even inside a worktree.

## CLI and ownership

The root invokes the CLI directly through Bash. JSON uses `--file FILE` (preferred for prose
and report bundles) or `--json JSON`; never interpolate issue text into shell. Output is JSON.
Inspect actual command help for spelling; no ad hoc state edits or invented transitions.
Mutations require the latest `--generation N` except init/create/stop; claimed operations
also require the exact session-specific `--owner TOKEN`. Consume each returned generation.
On error reload `show ID`: the operation may have persisted state before failing. Always
release your claim in finally with freshly loaded generation, including on failure. Never
steal an ambiguous claim; verify a prior runner stopped before explicit owner release.

Runtime files: `.claude/factory/deliverables/<id>/{plan.md,state.json}` and local reports/logs.
State includes approval/execution digests, stage/status, branch/worktree, revision, initial
remote head, runner evidence, independent reports, originating-stage retry counts,
blocker/stop/owner and publication ledger. State is local, not a portable backup. New assignments record `worktreeMode:reused|created`;
reused trees and legacy trees without that marker never grant automatic cleanup permission.
Branch/path assignments are reserved across deliverables, including completed ones. Legacy
`done` stays done; missing execution settings never imply approved commands or backlinks.

## Payload contract

| Command | JSON payload / result |
|---|---|
| `create` | `id`, full Markdown `plan`, normalized requirement `source` (or null), `kind`, `complexity`, `risk`, `execution`; optional `dependencies` |
| `approve ID` | `{planDigest,executionDigest}`; approval covers the exact plan, commands/policy and eventual push/PR; records `approvalExecutionDigest` |
| `start ID` | Optional `{currentWorktree}` preserves invocation identity; otherwise inspect the `--repo` checkout. Reuse an eligible linked feature tree, else create `factory/ID` under `<main-checkout>/.claude/factory/worktrees/ID`. Explicit `{branch,worktree}` forces creation and cannot combine with `currentWorktree`; repeat start preserves assigned identity |
| `checkpoint ID` | Metadata `{risk}` (and kind/complexity only when supported) from preparation's actual effect assessment, preserving other metadata; do not invent revision SHAs |
| `pin ID` | Optional `{restartBuild:true}`; computes Git SHAs, validates clean registered tree and preserves initial remote snapshot |
| `baseline ID` | No payload; runs approved commands and persists runner evidence for QA |
| `conclude ID` | `{stage,planDigest,revision,reports:[<full independent reports>]}`; validates bundle and atomically saves reports/decision/transition |
| `halt ID` | `status` blocked/failed/paused, `detail`, `recommendation` |
| `replan ID` | Revised `plan` and any changed `source`, `dependencies`, `risk`, `execution`; revokes approval, retains budgets |
| `resume ID` / `refresh ID` | Helper fetches fresh snapshots; `acknowledgeStop:true` only for explicit user start/resume |
| `external ID` | `operationId`, `action` create_item/update_item/link_items, provider-method `args`, `approvedRequestDigest` |
| `publish ID` | Humanized `{title,body}`; guards evidence/remotes/operations and advances to `done` itself |

`claim` and `release` have no payload. `config`, `show`, `list`, `requirement`, `types` and
`operation` support setup/inspection; status must remain read-only. Legacy report/advance/
retry interfaces cannot bypass runner or approval guards. Use checkpoint only for validated
preparation metadata in this loop, then pin for computed identity. `conclude` already debits
remediation; do not additionally call `retry`/`advance`.

`revision` is `{headSha,baseSha,mergeBaseSha,remoteHeadSha}` with full Git SHAs; absent new
remote branch uses `remoteHeadSha:""`. Only CLI pin computes it; do not guess SHA values.
`risk` is `{level:"low"|"high"|"unknown",reasons:[...],effects:[...]}`; lowering established
high risk needs an explicit revised plan. Reports bind `stage`, `purpose`, `planDigest`,
`revision`, `status`, `findings`; truth reports also include numeric `confidence`.

## Approved execution

```json
{
  "commands": [{"argv": ["python3", "-m", "unittest"], "cwd": ".", "timeout": 120}],
  "publication": {"trackerBacklink": false}
}
```

The example is not a default command to execute. Choose repository-specific commands with
actual assertions. `cwd` is relative inside the worktree, timeout in seconds. No implicit
shell; do not parse issue/Markdown prose into commands. An interpreter or script is still
code execution, not sandboxed by argv. `executionDigest` is canonical JSON SHA256 of this
exact contract (sorted keys, separators `(',', ':')`); use CLI-returned digests for approval.
Optional `publication.githubIssueLink` is a strict boolean: absent/false preserves textual
links, true enables only the provider-generated native GitHub issue reference. For new
GitHub issue → GitHub PR plans, propose true and explain closure occurs on human merge into
the validated default branch. It is independent of trackerBacklink (comments/ADO links).
Do not insert the new key into existing approved contracts; absence retains its old digest.
A publish payload cannot enable it. Incompatible sources/targets stop before push, without
retargeting or silently downgrading. Plain draft prose still cannot contain closing keywords.
Changing commands or publication policy requires reapproval. At least one meaningful
executable verification is required in this version; empty commands cannot pass. A purely
manual baseline has no supported schema yet. Non-scriptable criteria remain separate QA
evidence and never become fictional automated passes.

Dependencies require typed `pr` references and verified `integrated:true`; resume/publication
check merge evidence and ancestry on configured base, not just closed tracker status.
External approval digest is canonical SHA256 of `{"action":...,"args":...}`. Humanize and
present exact payload before approval. Creation args: `title`, `body`, optional `item_type`;
additive update: `ref`, `text`; link: `child`, `parent`, `relation`. Reconcile pending/uncertain
ledger operations by read-back, never blind resend. Textual PR reference is distinct from
tracker mutations: `trackerBacklink:false` authorizes no comment or native ADO attachment.

Checks workflow input is `{repo:<main-checkout>,deliverableId:<id>,stage,checkpoint:<full
validated state>,tier?:"low"|"medium"|"high"}`. Output is `{stage,planDigest,revision,reports}`.
It has no CLI/owner/lifecycle role. Start a fresh stage run from durable state on recovery.
