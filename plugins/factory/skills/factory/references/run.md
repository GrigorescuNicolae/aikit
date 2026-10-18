# One explicitly selected activity

This is not an automatic root loop. Only the user invokes Plan, Investigate, Build, Review,
QA or Publish. Read references/command-contract.md and config.md. Root uses deterministic
CLI through Bash; workers never own lifecycle/provider operations. Follow actual help and
returned schema. If an operation is unavailable, block rather than invent flags.

## Common writer lifecycle

1. Read show/state; terminal done only reports its existing result. Legacy v1 is read-only:
   incomplete work needs explicit adopt with renewed manual contract, revocation of old
   proof/approval and reconciliation of uncertain operations. Never run old automatic stages.
2. Claim with session owner. On abandoned ownership, verify the prior runner is stopped and
   obtain explicit takeover; recover fences the old owner. Use latest generation throughout,
   reload after errors, and release in finally. Never steal an ambiguous live claim.
3. Reconcile approval, requirement, registered worktree/branch and actual Git state. Retain
   dirty edits, unpinned commits, external ledger and remediation counts; no reset/WIP ritual.
   Changed contract needs reapproval. Stop/scope/safety gates return to the user immediately.
4. Select only this invocation through begin. Build/QA need a unique assigned preparerId:
   generate its context identifier, record begin, then launch the separate worker with that
   identifier and approved full context. Assign the independent reviewer a different context
   identifier. Root verifies actual separate Agent launches; retain runtime agent IDs when
   available. No extra register/wait handshake or invented hidden runtime identity. Before
   launching the preparer, call start after begin with captured currentWorktree to assign or
   revalidate the eligible reused/isolated worktree; announce the returned branch/path/mode.
5. Save bounded outcomes through supported helpers; conclude stays on the selected activity
   and recommends a next command, not an automatic transition. Release even on failure.

## Build / optional QA internal sequence

- Build requires approved spec/technical approach; QA can approve a small standalone
  behavior-preserving contract with editPaths, authority, criteria and commands.
- Supply builder-role.md or test-improver-role.md to the separate worker, which invokes
  engineering leaf skills. Root coordinates rather than edits product/tests itself.
- After preparation, pin the clean actual revision. Run baseline through code in the CLI
  at stage build or qa: real process execution, timeout/stop handling, durable logs and exit
  results. Never manually manufacture baseline or copy a worker's claim into runner proof.
- Record acceptance evidence for every required criterion using acceptance. Required
  manual/browser/live evidence is not replaced by passing scripts; leave unavailable proof
  pending, including evidence that only the human can supply.
- Run ONE separate reviewer with explicit spec/authority and reviewer-role.md. Direct Agent
  is enough; the optional checks workflow is only a one-independent-reviewer adapter. It
  owns no CLI state, lifecycle, publication or nested agents. Never start another public
  factory command to get internal review. No routine Standards/Spec fanout.
- Pass the complete independent report to conclude. Root follows persisted decision and
  evidence, not a free-text worker "done". reviewerId must differ from preparerId.
- Allow at most two in-scope remediation rounds across resume. Route fixes back to the
  preparer, then pin the new revision, rerun actual commands/affected proofs and obtain a
  fresh independent review. Missing data needs evidence, not an automatic code retry;
  product/scope/policy/new-dependency decisions need the user.
- Complete only for implementation + all required criteria + current green runner + final
  independent review at the approved revision. Crash/unreviewed/pending means incomplete or
  blocked. QA is not mandatory after Build; optional QA edits need their own fresh review.
- Stop after the selected activity. Ready evidence can recommend Publish but cannot invoke
  it. Never push/create a PR from Build or QA.

## Other commands

Plan explores/grills, persists and approves exact contract digests, then recommends only.
Investigate records its precise question/evidence/conclusion/unknowns and stops; a prototype
needs separate consent. Standalone Review is read-only and does not enter this writer loop.
Publish requires explicit invocation, begin command publish and current complete evidence;
use references/publication.md and existing guarded publisher. Successful publish already
finishes done: no second advance. No merge or automatic next activity.

Every exit reports result, evidence, blockers and ONE next recommendation with its reason.
