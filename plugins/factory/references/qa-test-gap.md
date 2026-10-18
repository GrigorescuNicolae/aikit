# Concrete test gaps

Use within an explicitly approved QA scope or the single independent review, not as another
mandatory auditor. QA is optional and does not require full Plan ceremony. Read the approved
authority/behavior-preservation contract, allowed test paths, criteria and exact revision.

1. Map each criterion to an actual assertion file:line and unit/integration/e2e level, or
   mark missing. Merely executing a path is not an assertion.
2. Probe relevant boundaries/error paths: zero/one/many, empty/null, limit-1/limit/limit+1,
   Unicode, other user's identity, retries/double-submit and concurrency. For UI behavior,
   consider loading/empty/error/disabled states, accessible role/name and keyboard focus.
   Pick cases justified by changed risk; do not grow a generic test checklist into scope.
3. Test the tests: own-mock assertions, expected values recomputed by the implementation,
   assertions unable to fail and unverified dependency assumptions are weak evidence.
4. For test edits use TDD/meaningful red and green where feasible; disclose limitations.
   Product fixes, ambiguous behavior, changed requirements and new dependencies need a human
   gate. Never silently change product code to force tests green or invent desired behavior.
5. Root runs the real CLI runner after edits and obtains its own separate independent review
   at the new revision. Earlier Build review cannot cover later test changes. Required
   manual/browser/live proof remains separate and pending if unavailable.

Return concrete gaps, witnesses, actual commands/results and limits. Missing information is
insufficient_data, not an empty clean report. Findings are recommendations, not permissions.
