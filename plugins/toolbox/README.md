# toolbox

`◆ Toolbox` in the prompt footer (or `/toolbox`) opens a box above the prompt with four tabs: **View** (`v`), **MCP** (`m`), **Plugins** (`u`) and **Setup** (`s`). Only the open tab is drawn.

## View

| Toggle | Key | Default | What it does |
|--------|-----|---------|--------------|
| Pro View | `p` | **on** | Redraws the transcript in Tokyo Night: tool calls folded into [groups](#tool-call-groups), each call one line with a Nerd Font icon, its summary, `+/-` counts and duration; task rows; markdown, code blocks on a background, diffs colored by line, mermaid `sequenceDiagram`, `flowchart`/`graph`, `stateDiagram`/`stateDiagram-v2`, `classDiagram` and `erDiagram` blocks drawn as diagrams; a `You` / `Claude` header with turn duration, output tokens, cache hit and stop reason. |
| Edit diffs | `d` | on | Show the unified diff under each edit of an unfolded group (Pro View only). |
| Tool outputs | `o` | off | Show the last 10 lines of each shell call, stderr included (Pro View only). |
| Factory | `f` | off | A band above the prompt, open toolbox or not, with what the [swamp](https://github.com/swamp-club/swamp) [stagecraft factories](#factory) wait on you for. |

Headers distinguish the speaker and phase: cyan `▌ You`, purple `▌ Claude › working` for progress text, and green `▌ Claude` with metrics on the final reply. A live text becomes green when its turn completes; earlier progress headers stay purple.

Toggles are remembered across sessions. Turn Pro View off and the engine draws the transcript itself again.

### Tool call groups

Calls the model makes with no text between them fold into one line: `▸ Searched the web 4 times, read 2 files and ran 3 agents ✓ · 12.4s`. Click the line to unfold the group into its rows, diffs and outputs; click again to fold it. While the group works, the line names the call running now. A call that fails shows under the folded line, which then ends in `✗`. ctrl+o (or `--verbose`) draws every call in full. `AskUserQuestion` and the plan-mode calls stay on their own. Groups are built as the session runs, so a resumed session's earlier calls draw one line each.

## Factory

With **Factory** on, the band is always there. Without a [stagecraft](https://swamp-club.com) factory in `models/@swamp/stagecraft/factory/` (or without swamp at all) it says `No factory here`, why, and offers `Build a factory`, which asks Claude to set one up with you through the `stagecraft` skill. Otherwise it reads each factory's `waiting` record and shows `nothing waits on you`, or one line per work item a person holds: `✋ issue-9 · showcase · approve result-approval · or reject · 2h`, the gates to approve, the manual ways back open to you, and how long it has waited; `⏸` marks one parked at a cycle or dispatch limit. You decide in the stagecraft studio or by telling Claude; the band records nothing. `Studio` starts the repo's studio (`swamp behavior run <studio> serve`) for the session and turns into its link; with no studio yet it reads `Set up studio` and asks Claude to create one. The band looks again after each `swamp behavior run`, `swamp model run` or `swamp workflow run` call, and when you press `⟳`.

## MCP servers

No servers come with it: you choose your own. The **MCP** tab lists the profiles in `~/.claude/mcp-profiles/` (under `CLAUDE_CONFIG_DIR` when set), each a `<name>.json` holding a plain `{"mcpServers": {...}}` block; the ones this instance was started with are already ticked. Pick profiles (`1`–`9`) and the permission mode (`r`: Auto, or Skip permissions), then press `a`. More than five profiles go into two columns; `Reset` goes back to the ones this instance runs.

- **Inside [Orca](https://github.com/stablyai/orca): `Restart`.** A new tab in the same worktree (PowerShell on Windows) waits for this Claude to exit, then runs `claude --mcp-config <profiles> --resume <this session>`; this tab closes. Same session ID, new MCP servers, never two instances on one transcript.
- **Elsewhere: `Open new`.** A new terminal window runs the same with `--fork-session` (a copy under a new session ID), since this window cannot be closed for you. Close the old one yourself. The terminal is `$TERMINAL`, else the first of kitty, ghostty, wezterm, konsole, alacritty, foot, gnome-terminal, xterm on `PATH`; on Windows a new PowerShell window.

To make a profile, write the file by hand, or add the server the usual way (`claude mcp add …`, which makes it start in every session) and import it: servers that start by themselves from `~/.claude.json` are listed under *Always on* (`↧ name`), and pressing one writes its config to a profile and runs `claude mcp remove` for it. The way back is folded under `▸ Make a profile always on` (`e`); open it and press `↥ name`: it runs `claude mcp add-json -s user` for each server in the profile, then deletes the profile file. A server that already starts by itself with another config is never overwritten. A profile's `${VAR}` is filled from Claude's environment, so put secrets in the `env` block of `~/.claude/settings.json`.

## Plugins

`Update all` (`a` on the **Plugins** tab) refreshes the marketplaces, then runs `claude plugin update` for every installed plugin and says which moved. Restart Claude to load them.

Icons need a [Nerd Font](https://www.nerdfonts.com) in the terminal.

## Setup

Optional tools the toolbox uses when they are on the machine, each with its state and an `Install` button (`i`).

| Tool | Used for | Install |
|------|----------|---------|
| [mermaid-ascii](https://github.com/AlexanderGrooff/mermaid-ascii) | Pro View draws mermaid `flowchart`s with it: clearer loops and edge labels than the built-in renderer | Downloads the latest release into `~/.claude/toolbox/bin`; a copy on `PATH` is used too |

Without it, flowcharts fall back to the built-in renderer below. A flowchart runs the binary once per session (about 10 ms), then is redrawn from memory.
State, class and ER diagrams always use the built-in renderer; no external tool is needed.
A diagram wider than the transcript stays as source, its label saying how wide it would be.

## Install

```
/plugin install toolbox@aikit
```

Develop: `claude plugin test ./plugins/toolbox`, live with `claude --plugin-dir ./plugins/toolbox`.

## Credits

State, class and ER diagrams, and flowcharts without mermaid-ascii, are laid out by [beautiful-mermaid](https://github.com/lukilabs/beautiful-mermaid) 1.1.3 (MIT),
bundled with [entities](https://github.com/fb55/entities) (BSD-2-Clause) as one local file,
`hooks/vendor/beautiful-mermaid.js`: a hooks module cannot load npm packages. Only `renderMermaidASCII`
is kept; the ELK layout engine it uses for SVG is stubbed out. Sequence diagrams stay on our own
`hooks/sequence.ts`. To regenerate, install `beautiful-mermaid` and bundle
`export { renderMermaidASCII } from 'beautiful-mermaid'` with esbuild (`--bundle --format=esm
--platform=neutral --main-fields=module,main --minify`), aliasing `elkjs/lib/elk.bundled.js` to a
module whose default export throws, then put the header comment back.
