# Decisions, routing and gates

Workers run unattended for ONE approved local plan. No AskUserQuestion, grilling,
tracker writes, push/PR operations or nested agents. Return decisions to the interactive
orchestrator; never wait for answers in a worker or silently pick a new product requirement.

## Local skill routing

Use the approved plan's kind/technical approach, not issue labels:

| Kind | Skills |
|---|---|
| bug | `engineering:diagnosing-bugs` before a solution if cause is still unknown, then `engineering:tdd` |
| feature/UX | `engineering:tdd`; `engineering:codebase-design` for an agreed new seam |
| refactor/tech-debt | `engineering:codebase-design`, then `engineering:tdd` |
| tests | `engineering:tdd`, no product implementation |
| docs | no TDD unless executable behaviour changes |

Always use `engineering:ponytail` and `engineering:verification-before-completion` for
implementation. Use existing test tools; never add a test framework just for this task.
Prefer the lowest test level reproducing the behaviour: unit, real-collaborator integration,
then e2e. A live third party requirement is an explicit verification gap, not a green test.
Tests must fail for the intended reason and survive behaviour-preserving refactoring.

The workflow launches Standards and Spec independently; never invoke the nested
`engineering:code-review` orchestrator. Use design vocabulary without its optional agents.
`implement` stays manual. `to-tickets` and `humanizer` are model-invocable helpers, not
write authorization: splitting/interviews belong to the root; humanizer only edits public
item/PR prose, not code or internal reports. Do not retry forbidden skills under aliases.

## Decision ladder

Approved criteria → repository precedent → smallest reversible in-scope implementation.
Record a non-obvious choice and rationale in the local report. This ladder cannot authorize
scope, public-contract or safety changes. Any unsettled seam or acceptance criterion,
required destructive operation/deployment, unapproved auth/money/permissions/trust-boundary
change, new prerequisite or insufficient evidence is a human gate at ANY stage.

Persist reason, evidence, one recommendation, decision needed and preserved work using
`${CLAUDE_PLUGIN_ROOT}/references/block-template.md`; return control immediately.
CLI `conclude` computes Human > Code > Verification. Root follows persisted
`conclude.decision.outcome` (`pass`, `blocked`, `remediate`), never a worker override.
Code routes to Build. Verification originating in Build stays Build; all other Verification
routes to QA. Insufficient data or truth confidence below 70 blocks for evidence without
automatically spending a code retry. Over-engineering alone is nonblocking Should fix and
cannot lower truth confidence. Each remediation debits its originating stage, maximum two
across resume; exhaustion gates to the human. No second retry debit or finalize at pass.
Reviewers never fix their own findings; root dispatches the appropriate Build/QA preparer.

## Complexity and risk are separate

Complexity/model choice is local to the plan; never add tracker control labels. Risk is
about effects: security/auth, money, destructive data/schema changes, public contracts,
concurrency and gaps in verification. A small diff can be high risk; line count never
defines safety. Unknown risk requires the cautious audit/truth path, not a low-risk waiver.
Document why checks are required or omitted. Scope drift always returns for approval.
