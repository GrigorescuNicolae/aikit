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

## Repo layout

```
aikit/
├─ .claude-plugin/
│  └─ marketplace.json      # marketplace manifest
└─ plugins/                 # one directory per plugin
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
