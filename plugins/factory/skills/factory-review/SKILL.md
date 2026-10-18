---
name: factory-review
disable-model-invocation: true
description: Independently inspect an explicit target and base read-only against an agreed scope and spec, documented behavior or technical correctness alone. Findings are recommendations, never authority to fix, advance or publish.
argument-hint: "[target/range and base; scope/spec reference]"
---

# Standalone read-only review

Read `${CLAUDE_PLUGIN_ROOT}/references/command-contract.md` and
`${CLAUDE_PLUGIN_ROOT}/references/reviewer-role.md`.
This command is independent inspection, not a state transition or an implementation loop.

1. Resolve the exact target (commit, PR head, branch or working diff), base/merge-base and
   allowed scope. Record full SHAs and dirty/untracked boundaries. Ambiguous target/base
   requires clarification before review; never silently review a different range.
2. Establish authority: explicit spec/plan, documented behavior or technical correctness
   only. No spec means technical-only review; never certify functional acceptance or invent
   product requirements. Do not force standalone Review through a full Plan ceremony.
3. Launch one separate read-only reviewer with explicit scope/authority and
   `${CLAUDE_PLUGIN_ROOT}/references/reviewer-role.md`. It invokes
   `engineering:ponytail-review`, reads connected code and reports spec/authority,
   correctness and test coverage distinctly. No nested agents or repeated Standards/Spec
   fanout. Read-only inspection does not authorize scripts that mutate tracked files,
   fixture stores, services or external state; report unavailable execution evidence.
4. Return bounded findings with severity, evidence/file:line and recommendations. Identify
   what could not be checked. If the target moved, mark the verdict stale rather than reuse it.

Strictly read-only: no code/test fixes, commits, claim/begin/conclude/advance, tracker writes,
publication or automatic command chaining. Return the report in conversation; no deliverable
mutation is required. This report is not a shortcut to publication eligibility.
End with result, evidence, blockers, and ONE recommended next action with its reason.
Recommendations are not authorization to fix or invoke another command.
