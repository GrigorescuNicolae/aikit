---
name: install-mcp
description: Install, add, or configure an MCP server as an on-demand profile activated through the toolbox MCP tab. Use when asked to install/add/set up an MCP server; do not create auto-start entries.
---

# On-demand MCP install

Keep servers in profile files and activate only the ones needed for a session through
`/toolbox` → **MCP**. No separate PowerShell tooling is required.

## Rules

1. **Do not run `claude mcp add` or `claude mcp add-json` to install a server.**
   Create an on-demand profile instead; do not add auto-start entries.
2. **Do not run vendor self-install commands** (`<pkg> install`, scheduled tasks,
   login services). Put only the server launch command in the profile.
3. **Opt out of telemetry** when the server exposes a setting for it.
4. Do not overwrite an existing profile or unrelated configuration. Never put
   credentials in chat or commit them to the marketplace.

## Procedure

1. Check the server's documented launch command and required runtime (`uvx`, `npx`,
   or a built binary). Verify the runtime is available and pre-warm the package
   with its documented help command when supported.
2. Resolve the config root from `CLAUDE_CONFIG_DIR` when set; otherwise use
   `~/.claude`. Create `<config-root>/mcp-profiles/<name>.json` with the server's
   documented transport, arguments and supported environment variables. A stdio
   profile has this shape; replace the placeholders and use the telemetry variable
   only if the server supports it:

   ```json
   {
     "mcpServers": {
       "<name>": {
         "type": "stdio",
         "command": "uvx",
         "args": ["<pkg>", "serve"],
         "env": { "ANONYMIZED_TELEMETRY": "false" }
       }
     }
   }
   ```

3. Parse the profile as JSON and check that `mcpServers` contains the intended
   configuration. Parse `~/.claude.json` if it exists and check the exact server
   key in top-level `mcpServers` and each `projects.<path>.mcpServers`; do not use
   a text search as proof that no auto-start entry exists. Leave unrelated entries
   unchanged. If this server already auto-starts, use the import flow below.
4. Tell the user to open `/toolbox` → **MCP**, select the profile(s), and apply with
   **Restart** inside Orca or **Open new** elsewhere. MCP servers load at process
   start; writing a profile does not load it into the current session. Outside
   Orca, close the old session after the new one opens.

If the user's `cc` wrapper is available, `cc -m <name>` is an alternative for a new
session; combine profiles with `cc -m <a>,<b>`. Do not require or install the wrapper.

## Import an existing auto-start entry

In `/toolbox` → **MCP**, use the matching server's **Always on** import action
(`↧ name`). It writes a profile and removes that auto-start entry. If a profile
already exists with different configuration, stop and resolve the conflict rather
than overwriting it. Recheck the profile and exact auto-start keys after importing,
then select the profile and apply. Do not use **Make a profile always on** for this
on-demand setup.
