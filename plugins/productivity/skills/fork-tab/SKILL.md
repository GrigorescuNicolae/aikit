---
name: fork-tab
disable-model-invocation: true
description: Fork this conversation into a new Orca tab with the full history so far. This tab stays exactly as it is; continue in another direction in the new one.
argument-hint: "[tab title]"
allowed-tools: ["Bash(orca terminal create:*)", "Bash(orca terminal switch:*)"]
---

# Fork to a new tab

1. Read `CLAUDE_CODE_SESSION_ID` from the environment. Missing → say the session id is not
   exposed and stop.
2. If `ORCA_TERMINAL_HANDLE` is set (running inside Orca), open the fork in a new tab of the
   same worktree, passing the model you are running as so the fork does not fall back to the
   default:

   ```bash
   orca terminal create --worktree current --json --title "fork: <title>" \
     --command "claude --resume <session-id> --fork-session --model '<model-id>'"
   orca terminal switch --terminal <handle from the JSON result>
   ```

   Don't pass `--focus` to `create`: it times out waiting for the handle; `switch` brings the
   tab forward reliably.

   `<title>` is `$ARGUMENTS`, or a 2-4 word name for the current topic when empty.
3. Outside Orca, print that `claude` command for the user to run in a new terminal.
4. Reply with one line: the tab title and that this conversation is unchanged. Do nothing else
   in this turn — anything you do here also lands in the fork's history.
