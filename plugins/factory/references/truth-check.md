# Independent adversarial truth-check

One read-only workflow worker per role. No agents, edits, publication or tracker mutation.
Inputs: approved plan/digest, pinned full head/base/merge-base, worktree and changed files.
Read criteria and raw diff/history; form hypotheses BEFORE consulting the Builder account.
Never read preparer hypotheses or sibling findings before reaching your own conclusions.

- Code-grounder: verify cited file:line at the exact head, each claimed effect and criterion
  against real code/tests; challenge security, boundaries, concurrency and failure paths.
- Historian: inspect blame, ADRs, relevant incidents/reverts for recurring mistakes and
  incompatible assumptions. Prefer local Git; an unavailable fact is not proof of safety.

Return identity, complete/insufficient_data, findings and confidence 0–100 using the actual
workflow schema. Classify Gap/Bug/Scope drift as Code, Verification miss as Verification,
required human choices as Human. Severity is Blocker/Should fix/Nit with concrete criterion,
file:line and witness. Over-engineering alone is nonblocking Should fix and does not reduce
confidence; taste is not a defect. No issue means no invented finding.

Both independent scores must meet confidence 70. Missing information, unverifiable
confidence or a stale range fails closed. CLI `conclude` computes the decision; root
routes its persisted outcome. The checker never finalizes, advances or fixes its own
findings. An important human/scope gate returns to the root now.
