# statusline

A band above the prompt, right under it on every turn:

```
aikit  ⎇ main                                Opus 5.5  $1.84  ━━━━━━──── 60%
```

- **Left**: project folder and git branch.
- **Right**: model, session cost, and a 10-cell context bar (green under 50%, yellow under 80%, red above). Past 80% it also shows `tokens/window`.

Refreshed at session start and after every turn. It steps aside while a survey is showing.

## Install

```
/plugin install statusline@aikit
```

Develop: `claude plugin test ./plugins/statusline`, live with `claude --plugin-dir ./plugins/statusline`.
