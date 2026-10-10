# aikit

> Personal Claude Code plugin marketplace: install-ready commands, subagents, hooks, and skills.

Small, single-purpose Claude Code plugins I use day to day. Add the marketplace once, then install only what you need.

## Install

```
/plugin marketplace add GrigorescuNicolae/aikit
```

Then browse and install:

```
/plugin                # interactive picker
```

## Plugins

| Plugin | Description | Skills |
|--------|-------------|--------|
| [media](plugins/media) | Media skills for Claude Code. | `/watch` |
| [productivity](plugins/productivity) | Productivity skills for Claude Code. | `/teach` · `/grill-me` · `/to-questionnaire` |

## Shell: `cc` and on-demand MCP

MCP servers bind at process start, so instead of auto-starting every server in
every session, they live in git as profiles and are switched on per launch:

```
cc                         # claude
cc -m comfy-mcp,drawio     # claude + those MCP servers, this session only
mcp                        # move servers out of ~/.claude.json into profiles
mcp -l                     # what's usable here / what still auto-starts
```

Install once per machine — links the commands and creates `~/.config/aikit/secrets.env`:

```
sh shell/install.sh                 # Linux, fish (add -y to accept every prompt)
pwsh shell/install.ps1              # Windows, PowerShell
```

On Linux the commands are fish functions. `install.sh` checks for fish >= 3.5 and
offers to install it (apt, pacman, dnf, zypper) and to make it your login shell.
Scripts with a `#!/bin/bash` shebang keep running in bash either way.

Profiles are in `mcp-profiles/{common,linux,windows}/`; a machine sees `common` plus
its own OS. Secrets and machine paths are written as `${VAR}` (Claude expands them,
`${VAR:-default}` works too) and set in `secrets.env`, which `cc` exports into
claude's environment only. `secrets.env.example` lists every variable a profile
needs; `mcp` adds entries to both when it pulls a secret out of a server config.
Both shells share `shell/aikit_mcp.py`, so they behave the same.

## Repo layout

```
aikit/
├─ .claude-plugin/
│  └─ marketplace.json      # marketplace manifest
├─ plugins/                 # one directory per plugin
├─ mcp-profiles/            # on-demand MCP servers: common/ linux/ windows/
├─ shell/                   # cc + mcp for fish and PowerShell, installers
└─ secrets.env.example      # variables the profiles reference (values never committed)
```

## Developing a plugin

Validate before pushing:

```
claude plugin validate .                     # whole marketplace
claude plugin validate ./plugins/<name>      # a single plugin
```

Test locally without pushing:

```
/plugin marketplace add ./     # add this repo from disk
/plugin install <name>@aikit
```

## License

[MIT](LICENSE)
