---
name: explain
description: "Explain a bug, an issue or a pending decision to the person who decides: feature, problem, a real case, what the fix changes, the options."
disable-model-invocation: true
argument-hint: "[issue, bug or decision; omit for the current topic]"
---

Explain `$ARGUMENTS` (or the current topic) to someone who decides on the product, not on the code. Look up what you need first; never guess. Answer in the conversation's language. By default use this order, one short section each; an explicit request for another order or focus ("the problem first", "only point 4") overrides it, and a section that does not apply is skipped:

1. **How it works.** The feature as it runs normally, step by step, with the real numbers (limits, durations, counts), a table when there are several.
2. **The problem.** Only when something is wrong or missing. One sentence: what goes wrong and why. Say whether it is inherited or new. For a concept, a design choice or a pending decision, skip it; never write that something is "not a bug".
3. **The case.** One real example from the data, as a timeline: this happened at this time, then this. One case, not three.
4. **What the fix changes.** The fix, then every side effect it has elsewhere (other features, the demo, the numbers people see). Skip the section only when there is none.
5. **The options.** Only when a decision is needed: each in one or two lines, the recommended one first, with why.

No preamble and no remark about the answer's own structure: start with the first section. Product words, not code names; a code name only when the reader will need it later. No "sometimes" or "many" where a number exists. End with the one question that needs an answer, or none.
