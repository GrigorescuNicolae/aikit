# Local blocker / human gate

Any stage may stop. Persist this in the deliverable's local report and checkpoint, not an
issue/PR comment or board column. Preserve all work and return to the interactive root.
A recommendation never authorizes changing scope or bypassing a gate.

```markdown
## Blocked: <one-line reason>

**Recommendation:** <one concrete preferred action and its tradeoff>.

**Why:** <constraint, with evidence and exact plan digest/revision>.

**Decision needed:** <specific approval/action and owner>.

**Work preserved:** <deliverable ID, branch, worktree, full SHA, dirty files if any>.

**Evidence:** <commands/results, file:line witnesses, passed/failed/skipped checks>.

**Next:** <one action after the decision, including required reapproval/rechecks>.
```

Use a concrete reason: ambiguity, scope, safety, credentials, permissions, dependency,
uncertain external operation, stale evidence or exhausted remediation budget. No safe
recommendation yet? Recommend remaining paused and name the single missing fact/access.
Do not invent certainty, close/drop items, auto-unblock on tracker status or delete work.
The root presents the recommendation and obtains a decision through AskUserQuestion.
