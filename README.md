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
| [productivity](plugins/productivity) | Routing, planning, explaining and writing helpers. Start with `/ask`. | `/ask` · `/teach` · `/grill-me` · `/to-questionnaire` · `/show-me` · `/unslop` · `/humanizer` · `/wait-what` · `/communication-style` · `/fork-tab` |
| [media](plugins/media) | Give Claude eyes and ears on video. | `/watch` |
| [diagrams](plugins/diagrams) | Diagrams in one house style: Markdown-native or polished PNG/SVG. | `/mermaid` · `/d2` |
| [engineering](plugins/engineering) | Debugging, prototyping, test-first implementation, design, review, retrospectives. | `diagnosing-bugs` · `prototype` · `tdd` · `codebase-design` · `code-review` · `ponytail` · `ponytail-review` · `verification-before-completion` *(automatic)* · `/to-spec` · `/to-tickets` · `/implement` · `/ponytail-audit` · `/ponytail-debt` · `/retro` |
| [factory](plugins/factory) | Build → QA → review pipeline over a GitHub Project board; leaves PRs ready for you to merge. | `/factory` · `factory-build` · `factory-qa` · `factory-review` *(automatic, run by the pipeline)* |

Not sure which one? Install `productivity` and run `/ask`.

### Mods

Mods change Claude Code's own interface. They hook the engine (`hooks/register.tsx`) instead of adding skills.

| Mod | What it changes |
|-----|-----------------|
| [statusline](plugins/statusline) | A band above the prompt: folder, git branch, model, session cost, context-fill bar. |
| [vendor-workbench](plugins/vendor-workbench) | Developer-only `/vendor` pane for upstream skill checks, diffs, merges, skips and lint. Install only on the development machine. |
| [toolbox](plugins/toolbox) | `◆ Toolbox` in the prompt footer (or `/toolbox`) opens toggles. **Pro View** (on by default) redraws the transcript in Tokyo Night. |

## Shell: `cc` and on-demand MCP

MCP servers bind at process start, so instead of auto-starting every server in
every session, they live in git as profiles and are switched on per launch:

```
cc                         # claude
cc -m comfy-mcp,drawio     # claude + those MCP servers, this session only
mcp                        # move servers out of ~/.claude.json into profiles
mcp -l                     # what's usable here / what still auto-starts
plugins                    # update every installed plugin now (-m <marketplace>, -l to list)
```

`plugins` is the "now" button. Auto-update does the same in the background for
marketplaces that have it on (`/plugin` → Marketplaces → Enable auto-update), a few
minutes into a session; either way the new versions load on the next start.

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
├─ plugins/                 # one directory per plugin (skills and mods)
├─ mcp-profiles/            # on-demand MCP servers: common/ linux/ windows/
├─ shell/                   # cc + mcp for fish and PowerShell, installers
└─ secrets.env.example      # variables the profiles reference (values never committed)
```

## Developing a plugin

### Adding a skill

1. `plugins/<plugin>/skills/<name>/SKILL.md`, frontmatter `name` matching the directory.
2. **Decide typed vs automatic.** Default to `disable-model-invocation: true` (typed).
   Leave it off only when the skill should fire on its own, then add the name to
   `MODEL_INVOCABLE` in `scripts/lint-skills.py`, which enforces the list.
3. **The `description` is all the model sees when routing.** Write it as "what it does
   + when to use it", in English (only a skill's output may be Romanian).
4. **Bump the version** in both `plugins/<plugin>/.claude-plugin/plugin.json` and its
   `.claude-plugin/marketplace.json` entry. The marketplace compares versions, not
   content: without a bump nobody who installed the plugin gets the change.
   Pre-1.0: minor for a new, removed or renamed skill, patch for everything else.
5. Copied it from another repo? Record it: `python3 scripts/vendor-sync.py add ...`.
6. Check, then validate:

```
python3 scripts/lint-skills.py               # cross-file consistency (see below)
claude plugin validate .                     # whole marketplace
claude plugin validate ./plugins/<name>      # a single plugin
```

`lint-skills.py` checks what `validate` can't: frontmatter, typed-vs-automatic
allowlist, every backticked slash-command reference resolves, `${CLAUDE_PLUGIN_ROOT}` paths and
sibling `.md` links exist, versions match between the two manifests and were bumped
against `origin/main`, `vendor.json` is well-formed, and MCP profiles hold no literal
secrets, home paths, or Windows paths outside `windows/`.

### Developing a mod

A mod is a plugin whose `hooks/hooks.json` names a TypeScript module. Check it with:

```
claude plugin validate ./plugins/<mod>       # what it hooks, state contract
claude plugin test ./plugins/<mod>           # its tests/*.test.tsx
```

For live editing, run `claude --plugin-dir ./plugins/<mod>`: the session reloads the mod
when a turn that changed it ends. The engine writes the API types into
`plugins/<mod>/.claude-plugin/types/` (gitignored) on load, so `tsc -p plugins/<mod>`
type-checks it.

### Skills copied from other repos

`vendor.json` records, for every copied skill, its upstream repo, license, and the
commit it was last synced to. `merge` = still close to upstream; `watch` = heavily
adapted, port changes by hand.

```
python3 scripts/vendor-sync.py fetch         # refresh upstream clones (network)
python3 scripts/vendor-sync.py               # cached upstream status
python3 scripts/vendor-sync.py diff teach    # their delta only, without our edits
python3 scripts/vendor-sync.py merge teach   # 3-way merge into our copy, bumps sha
python3 scripts/vendor-sync.py skip grill-me # seen it, took what we wanted, bumps sha
python3 scripts/vendor-sync.py add <name> <source> <upstream path> <our path> [merge|watch]
```

After `merge`, review with `git diff`, resolve any conflict markers, bump the plugin
version, commit.

### On the machine you develop on

Add the marketplace from the clone instead of GitHub. Its plugins are then read
straight from the working copy (`claude plugin list` shows `Read from: <clone>/plugins/<name>`):
edit a skill or mod, run `/reload-plugins`, and the session has it. No version bump,
commit or reinstall needed to try a change.

```
claude plugin marketplace add /path/to/aikit     # replaces the GitHub source
claude plugin install <name>@aikit               # once per plugin
```

Other machines keep the GitHub marketplace and get changes through a version bump +
push, then `plugins` or auto-update.

## License

[MIT](LICENSE)
