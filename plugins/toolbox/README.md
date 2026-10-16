# toolbox

`◆ Toolbox` in the prompt footer (or `/toolbox`) opens a box above the prompt with three tabs: **View** (`v`), **MCP** (`m`) and **Plugins** (`u`). Only the open tab is drawn.

## View

| Toggle | Key | Default | What it does |
|--------|-----|---------|--------------|
| Pro View | `p` | **on** | Redraws the transcript in Tokyo Night: one line per tool call with a Nerd Font icon, its summary, `+/-` counts and duration; task rows; markdown, code blocks on a background, diffs colored by line, mermaid `sequenceDiagram`s drawn as diagrams; a `You` / `Claude` header with turn duration, output tokens, cache hit and stop reason. |
| Edit diffs | `d` | on | Show the unified diff under each edit (Pro View only). |
| Tool outputs | `o` | off | Show the last 10 lines of each shell call, stderr included (Pro View only). |

Toggles are remembered across sessions. Turn Pro View off and the engine draws the transcript itself again.

## MCP servers

No servers come with it: you choose your own. The **MCP** tab lists the profiles in `~/.claude/mcp-profiles/` (under `CLAUDE_CONFIG_DIR` when set), each a `<name>.json` holding a plain `{"mcpServers": {...}}` block; the ones this instance was started with are already ticked. Pick profiles (`1`–`9`) and the permission mode (`r`: Auto, or Skip permissions), then press `a`. More than five profiles go into two columns; `Reset` goes back to the ones this instance runs.

- **Inside [Orca](https://github.com/stablyai/orca) (Linux, macOS): `Restart`.** A new tab in the same worktree waits for this Claude to exit, then runs `claude --mcp-config <profiles> --resume <this session>`; this tab closes. Same session ID, new MCP servers, never two instances on one transcript.
- **Elsewhere: `Open new`.** A new terminal window runs the same with `--fork-session` (a copy under a new session ID), since this window cannot be closed for you. Close the old one yourself. The terminal is `$TERMINAL`, else the first of kitty, ghostty, wezterm, konsole, alacritty, foot, gnome-terminal, xterm on `PATH`; on Windows `start`.

To make a profile, write the file by hand, or add the server the usual way (`claude mcp add …`, which makes it start in every session) and import it: servers that start by themselves from `~/.claude.json` are listed under *Always on* (`↧ name`), and pressing one writes its config to a profile and runs `claude mcp remove` for it. A profile's `${VAR}` is filled from Claude's environment, so put secrets in the `env` block of `~/.claude/settings.json`.

## Plugins

`Update all` (`a` on the **Plugins** tab) refreshes the marketplaces, then runs `claude plugin update` for every installed plugin and says which moved. Restart Claude to load them.

Icons need a [Nerd Font](https://www.nerdfonts.com) in the terminal.

## Install

```
/plugin install toolbox@aikit
```

Develop: `claude plugin test ./plugins/toolbox`, live with `claude --plugin-dir ./plugins/toolbox`.
