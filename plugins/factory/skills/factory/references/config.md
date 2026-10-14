# config.json

`<repo>/.claude/factory/config.json`, committed. Onboard writes it.

```json
{
  "version": 1,
  "project": { "owner": "GrigorescuNicolae", "title": "my-app factory", "number": 3 },
  "repo": { "path": ".", "remote": "https://github.com/GrigorescuNicolae/my-app" },
  "base_branch": "main",
  "owner_login": "GrigorescuNicolae",
  "timezone": "Europe/Bucharest",
  "model_tier": "medium",
  "max_pr_lines": 400,
  "rebuild_cap": 2,
  "truth_gate": "non-trivial",
  "truth_threshold": 70,
  "max_workers": 0,
  "runs_dir": "docs/factory/runs",
  "target": { "url": null }
}
```

| Field | Meaning |
|---|---|
| `project` | the GitHub Project (v2) used as the board; `number` is what `gh project` takes |
| `repo.remote` | the repo the issues and PRs live in |
| `base_branch` | branches are cut from it; PRs target it |
| `owner_login` | the person who merges, named in `Next:` lines and Block comments |
| `timezone` | for history timestamps (`factory-pr-body --time`) |
| `model_tier` | default for `run`: `low` (haiku/sonnet/opus by card complexity), `medium` (sonnet/opus/session), `high` (opus for every card). `run --low` / `--high` override it |
| `max_pr_lines` | a card that would grow past this many changed lines is split instead |
| `rebuild_cap` | the same failure this many times in a row moves the card to Blocked |
| `truth_gate` | `off`, `non-trivial` (diff ≥ 10 lines or security/auth/payments/migration label) or `always` |
| `truth_threshold` | adversarial-review confidence below this moves the card to Blocked |
| `max_workers` | 0 = every free card in a wave; a number caps the wave width |
| `runs_dir` | where QA evidence goes; no local run journal |
| `target.url` | optional running app for QA to test against |

Machine-local state, gitignored by onboard: `.claude/factory/cache/` (board ids),
`.claude/factory/run.lock` (one run at a time), `.claude/worktrees/` (lane worktrees).
