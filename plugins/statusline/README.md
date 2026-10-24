# statusline

A band above the prompt, right under it on every turn:

```
aikit  ⎇ main  ㊷                             Opus 5.5  $1.84  ━━━━━━──── 60%
```

- **Left**: project folder, git branch and how long the prompt cache stays warm: 60 minutes from the last main-thread turn, drawn as the minutes left inside a circle (`㊷`, `④`; Unicode stops at `㊿`, so 51–60 read `㊿`), green, yellow under 15m, red under 5m, `⓪` once it lapsed. It ticks every 30s.
- **Right**: model, session cost, and a 10-cell context bar (green under 50%, yellow under 80%, red above). Past 80% it also shows `tokens/window`.

Refreshed at session start and after every turn. It steps aside while a survey is showing.

## Install

```
/plugin install statusline@aikit
```

Develop: `claude plugin test ./plugins/statusline`, live with `claude --plugin-dir ./plugins/statusline`.
