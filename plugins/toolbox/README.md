# toolbox

`◆ Toolbox` in the prompt footer (or `/toolbox`) opens a small box of toggles above the prompt:

| Toggle | Key | Default | What it does |
|--------|-----|---------|--------------|
| Pro View | `p` | **on** | Redraws the transcript in Tokyo Night: one line per tool call with a Nerd Font icon, its summary, `+/-` counts and duration; task rows; markdown, code blocks on a background, diffs colored by line, mermaid `sequenceDiagram`s drawn as diagrams; a `You` / `Claude` header with turn duration, output tokens, cache hit and stop reason. |
| Edit diffs | `d` | on | Show the unified diff under each edit (Pro View only). |
| Tool outputs | `o` | off | Show the last 10 lines of each shell call, stderr included (Pro View only). |

Toggles are remembered across sessions. Turn Pro View off and the engine draws the transcript itself again.

Icons need a [Nerd Font](https://www.nerdfonts.com) in the terminal.

## Install

```
/plugin install toolbox@aikit
```

Develop: `claude plugin test ./plugins/toolbox`, live with `claude --plugin-dir ./plugins/toolbox`.
