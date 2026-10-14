# Independent QA test-gap audit

ONE read-only workflow worker. Do not spawn agents, edit tests/code, mutate GitHub or read
Builder's report/summary. Inputs are the issue acceptance criteria, pinned range/worktree
and changed-file list. Return a ledger and exact witnesses in the workflow findings, with
head/base/merge-base SHAs, `status` and `findings`.

1. **Ledger:** each criterion maps to an asserting file:line at unit/integration/e2e, or
   `none`. Running code without asserting the criterion is `none`.
2. **Edge cases:** each changed input/branch: limit−1/limit/limit+1; zero/null/empty;
   money/date rounding, timezone/month end; Unicode/long input; zero/one/many; logged out
   or another user's ID; every error path; double-submit; UI loading/empty/error/disabled;
   accessibility role/name/focus. Mark pinned (file:line), gap (exact witness) or n/a.
3. **Test the tests:** flag assertions on their own mocks, expected values recomputed with
   the implementation, or tests unable to fail.
4. **Rank:** High = criterion without a test or auth/money/security/data-loss gap. Medium =
   partly covered branch or missing loading/empty/error. Low = cosmetic. Return High as
   category Verification with blocking true; include rank and witness in detail. Medium
   and Low are nonblocking findings, not silently omitted.

An unavailable input/range is insufficient_data, never an empty clean report. The QA
finalizer owns red-first tests for High gaps, verification and Pass/Fail routing.
