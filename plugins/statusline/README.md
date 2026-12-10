# statusline

A band above the prompt, right under it on every turn:

```
aikit  ⎇ main                                 Opus 5.5  $1.84  ━━━━━━──── 60%
cache ▰▰▰▰▰▰▰▱▱▱ 3:41 / 5m · 98% from cache · warm, keep going
```

- **Left**: project folder and git branch.
- **Right**: model, session cost, and a 10-cell context bar (green under 50%, yellow under 80%, red above). Past 80% it also shows `tokens/window`.
- **Cache row**: the prompt cache of the main conversation, from the last request that read or wrote it (subagents left out):
  - the lifetime that request reported (`5m` or `1h`), counted from when the request started; a request that only read keeps the lifetime of the entry it read;
  - the time left as `42m` above five minutes and `m:ss` below, on a bar that is green, yellow at 40% left, red from the last minute (the last 6 minutes of an hour);
  - how much of that request's prompt the cache served;
  - what to do: `warm, keep going`; `send a message to keep 151k warm` once red; `next message re-saves 151k tokens` once expired, with `/compact first` from 100k tokens; `re-saved: model changed` (or `the cache had expired`, `prompt prefix changed`) when a request saved again what it should have read.

  It appears after the first cached request and starts over on `/clear`.

Refreshed at session start and after every turn. It steps aside while a survey is showing.

## Install

```
/plugin install statusline@aikit
```

Develop: `claude plugin test ./plugins/statusline`, live with `claude --plugin-dir ./plugins/statusline`.
