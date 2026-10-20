---
name: fork-worktree
disable-model-invocation: true
description: Fork this conversation into a new Orca worktree and tab with the full history so far. The current worktree and tab stay exactly as they are.
argument-hint: "[worktree name] [tab title]"
allowed-tools: ["Bash(orca worktree create:*)", "Bash(orca terminal list:*)", "Bash(orca terminal create:*)", "Bash(orca terminal close:*)", "Bash(orca terminal switch:*)"]
---

# Fork to a new worktree + tab

1. Read `CLAUDE_CODE_SESSION_ID` and `ORCA_TERMINAL_HANDLE` from the environment.
   - Missing `CLAUDE_CODE_SESSION_ID` → say the session id is not exposed and stop.
   - Missing `ORCA_TERMINAL_HANDLE` → say that Orca is required and stop.
2. Split `$ARGUMENTS` on the first space: first token is the worktree name (optional), the rest is the tab title (optional).
   - No worktree name → generate one: `fork-<date>-<time>`.
   - No tab title → use a 2-4 word name for the current topic.
3. Create the worktree as a child of the current one (same HEAD/branch state, nothing changes here):

   ```bash
   orca worktree create --name <worktree-name> --parent-worktree active --activate --json
   ```

   From the result take `result.worktree.id`, e.g. `<repo-id>::<path>`.
4. Identify the default shell terminal created with the worktree:

   ```bash
   orca terminal list --worktree id:<worktree-id> --json
   ```

   From the result take `result.terminals[0].handle` as `<shell-handle>`.
5. Open a forked terminal inside that new worktree, passing the model you are running as so the fork does not fall back to the default:

   ```bash
   orca terminal create --worktree id:<worktree-id> --json --title "fork: <tab-title>" \
     --command "claude --resume <session-id> --fork-session --model '<model-id>'"
   ```

   From the result take `result.terminal.handle` as `<fork-handle>`.
6. Close the default shell tab to keep only the forked session:

   ```bash
   orca terminal close --terminal <shell-handle> --tab --json
   ```
7. Bring the tab forward:

   ```bash
   orca terminal switch --terminal <fork-handle>
   ```

Don't pass `--focus` to `create`: it times out waiting for the handle; `switch` brings the tab forward reliably.

8. Reply with one line: the tab title and that this conversation and its worktree are unchanged. Do nothing else in this turn — anything you do here also lands in the fork's history.
