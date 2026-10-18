# Execute or resume one deliverable

The interactive root owns this loop. Invoke the bundled `bin/factory` directly through
Bash for every deterministic operation. No control agents, publisher agent, finalize
agent or Review preparer. Use Agent only for Build/QA preparation; the checks workflow
launches independent read-only leaf checks. Never write lane code in the root.

## Claim and recover

1. Capture the invoking checkout's absolute `git rev-parse --show-toplevel` before changing
   directories or resolving the main checkout. Keep it for the first `start.currentWorktree`.
   Read `config`, then `show ID` (or `list` to select one); shared state stays in the main
   checkout even when `--repo` names the invoking checkout. If already `done`, report the
   existing PR and return without launching any work.
2. Generate a session-specific owner token. `claim ID --generation N --owner TOKEN` uses
   the latest state generation. An ambiguous/live owner blocks takeover; never remove its
   lock by age. Keep the same owner for every claimed mutation, including publication.
3. In a try/finally lifecycle, call `resume ID` with the latest generation and
   `{acknowledgeStop:true}` only for an explicit user start/resume. Routine refresh does
   not acknowledge stop. Validate approval of both plan and execution contract, requirement
   snapshot, integrated dependencies, registered worktree/branch and publication ledger.
   Relevant drift needs reapproval/reverification; tracker status alone is not spec drift.
4. Before initial assignment, inspect the invoking branch and existing commits against the
   approved task. If their purpose is ambiguous, ask before including that work; Git
   cleanliness alone is not approval. Call `start ID` with `{currentWorktree:<captured path>}`.
   A clean registered linked checkout on a non-base attached branch, without unfinished Git
   operations or another deliverable assignment, is reused. Main/base/dirty/detached/occupied
   candidates get a new `factory/ID` tree at `<main-checkout>/.claude/factory/worktrees/ID`.
   Announce the returned `worktreeMode`, path and branch BEFORE Build: this is where the
   implementation lives and must not be deleted while running. Reused worktrees are never
   automatically deleted. Explicit `{branch,worktree}` requests create a new tree and cannot
   be combined with `currentWorktree`. A completed start preserves its recorded identity,
   even after changing the invoking checkout. Partial resources require reconciliation,
   never reset/adoption; the worker never creates or selects worktrees.
5. Resume may preserve dirty edits or a new unpinned commit in the same owned registered
   tree, invalidate old proofs and route to Build recovery. Launch Build to finish that
   work without demanding an artificial WIP commit. Changed identity, conflicts, unfinished
   Git operations or ambiguous edit provenance require a human decision. Pin/checks/publish
   still require a clean exact revision. Preserve unrelated dirty main-checkout files.

Use each command's returned state and generation as authoritative. On failure, reload
`show ID` before persisting a blocker or releasing: a failed operation may have advanced
state. Never blindly retry a stale-generation mutation or replay cached workflow output.

## Stage loop

At every boundary inspect persisted stage/status/stop request. Stop or a known Human gate
means no further launches. Continue an approved run without another interview at each step.
Build/QA return actual diff risk as `{level,reasons,effects}`. Before pin, root persists that
assessment through CLI `checkpoint` metadata `{risk}` (and kind/complexity only if allowed),
preserving other metadata and never supplying guessed SHAs. Then `pin` computes revision.
Normalize/validate through CLI; approved low risk must not waive audits after changed auth
or other sensitive effects. Established high risk can be lowered only by explicit replan.

1. **Build:** launch one Agent loading `factory:factory-build` with the approved plan,
   current state, assigned worktree and unresolved findings. It returns local preparation
   evidence; it cannot certify independent checks or mutate lifecycle state. After a clean
   authorized local checkpoint, root calls `pin ID` (optional `{restartBuild:true}` when
   invalidating later-stage proofs for substantive product changes). The CLI computes SHAs.
2. **QA:** launch one Agent loading `factory:factory-qa` to map criteria, add gap tests
   red-first and collect non-scriptable evidence. Product defects return to Build. Root
   calls `pin ID`, then `baseline ID` with no payload. The CLI runs the exact approved
   execution commands; do not supply a fabricated baseline report or inferred exit codes.
   A dirty/test-generated tracked change requires a new checkpoint and fresh checks.
3. **Review:** no preparation Agent or edits. Use the current clean pinned state directly.
4. For the current stage launch a fresh `workflows/factory-deliverable.js` with
   `{repo,deliverableId,stage,checkpoint:<full current validated state>,tier?}`. No `cliPath`
   or owner input. Build runs Standards + Spec; QA runs only the risk-required auditor
   (baseline is already in state); Review runs Standards + Spec and risk-required truth
   checks. Keep full returned bundles in local files and only summaries/paths in context.
5. Call `conclude ID` directly with `{stage,planDigest,revision,reports:[<full independent
   reports>]}` from that workflow's actual output. Do not send report paths in place of
   reports, inject a verdict, synthesize missing checks or replace findings with self-review.
   The store composes QA baseline from persistent runner evidence. Use the latest generation.
6. Route the **persisted `conclude.decision.outcome`**, never a worker's proposed verdict:
   - `pass`: use the advanced persisted stage and continue; no finalize Agent or second
     `advance`. After Review, proceed to publication.
   - `blocked`: stop launches, present blocker/evidence/recommendation and obtain the
     required human decision. Reapprove changed plan/execution before resuming.
   - `remediate`: follow the persisted target and originating-stage retry debit. Code goes
     to Build; Verification from Build stays Build, other Verification goes to QA. Send
     actual findings to that preparation worker; no reviewer fixes its own findings.
     Pin the resulting revision and run the required fresh stage checks again.

Human > Code > Verification. Missing/malformed/stale bundles fail closed without partial
acceptance; insufficient data or truth confidence below 70 blocks for evidence, not an
automatic code retry. Maximum two persisted remediation rounds per originating stage
across resume; never call `retry` again to double-debit a `conclude` decision. Reuse only
accepted exact plan/revision/stage/purpose evidence, preserving reviewer independence.

## Publish and release

After Review pass, follow `${CLAUDE_PLUGIN_ROOT}/references/publication.md`. Root applies
`productivity:humanizer` to public title/body, then directly calls `publish ID` with
`{title,body}` and current owner/generation. This command already advances to `done`;
never call a second `advance`. Textual item reference is allowed. Approved
`githubIssueLink:true` generates the native relation to the validated GitHub source; it
closes only on later human merge into the default branch. Do not author the closing line
in prose yourself. Tracker comments/ADO backlinks remain independently opted in via
trackerBacklink, default off; enabling native GitHub linking does not enable comments.

In finally, on success **or failure**, reload `show ID`, then `release ID` using the same
owner and latest generation if still owned by this session. Preserve reports, dirty work
and operation ledger. Do not steal/release another owner or hide a release error. Report
ID, stage/status, verified head, local evidence paths and PR URL or blocker/next decision.
Unknown external outcomes require read-back reconciliation, never blind write replay.
