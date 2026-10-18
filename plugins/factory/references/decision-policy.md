# Decisions, routing and gates

Root alone interviews the user and owns CLI state/provider operations. Workers run only the
approved local assignment: no nested agents, public factory command invocation, interviews,
tracker writes or publication. Return decisions and blockers immediately to root.

Builder/test-improver invokes engineering:ponytail, engineering:tdd and
engineering:verification-before-completion. Diagnose an approved bug with unknown cause via
engineering:diagnosing-bugs; engineering:codebase-design is for an agreed seam, without its
optional agents. A separate reviewer invokes engineering:ponytail-review and covers explicit
spec/authority, correctness and tests. Never invoke the nested engineering:code-review
orchestrator for the same check. Worker guidance lives in role references, not extra skills.

Use existing test tools; no framework/dependency merely for convenience. Prefer the lowest
test level reproducing the behavior, with real assertions and meaningful red where feasible.
Unperformed live/manual/browser checks are gaps, not green tests. Docs-only tasks need TDD
only when executable behavior changes, but cannot fabricate mandatory runner evidence.

Approved criteria -> repository precedent -> smallest reversible in-scope choice. This
ladder does not authorize new scope, contracts, dependencies, product decisions, destructive
operations or live access. QA only authorizes test improvement within approved paths;
product fixes require human approval. Review recommendations do not authorize any edit.
Grilling/splitting belongs to root; humanizer only edits public prose and grants no rights.

Conclude computes the decision from runner, criteria and independent review. Human gates
stop immediately; missing evidence blocks for proof rather than automatic code retries.
In-scope findings return to the selected activity's preparer for at most two remediation
rounds across resume, followed by real runner and fresh independent review. Reviewers never
fix their own findings. No auto-advance to QA, Review or Publish; next commands are user-only.

Risk follows effects (security/auth, money, destructive data/schema changes, public
contracts, concurrency and verification gaps), not labels/line count. Unknown risk warrants
careful evidence and a clear gate if needed, not speculative mandatory reviewer fanout.
Over-engineering alone is nonblocking; record the concrete tradeoff rather than taste.
Persist blockers using references/block-template.md. Release ownership on all exits and
return result, evidence, blockers and ONE recommended next action/reason.
