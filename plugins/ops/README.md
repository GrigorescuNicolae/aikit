# ops

Machine upkeep through [swamp](https://github.com/swamp-club/swamp) workflows. The skills here are thin: the workflow,
its behavior type and its rules live in [`swamp/`](../../swamp) at the root of this repo, so a skill and the workflow
it drives change in the same commit.

## Skills

| Skill | What it does |
|-------|--------------|
| `/cleanup` | Scans a drive or folder for stale build output, caches and temp files, reports the plan in chat, and deletes only the tiers you approve. The delete is bound to the scanned plan and skips anything modified since. Typed only. |

## Setup

1. Install the [swamp CLI](https://github.com/swamp-club/swamp).
2. Clone this repo. The installed plugin is a copy; swamp runs in the clone, where it keeps its run history in
   `swamp/.swamp/` (gitignored, local to each machine).
3. Point `AIKIT_SWAMP_DIR` at the clone's `swamp` folder, in the `env` block of `~/.claude/settings.json`:

   ```json
   { "env": { "AIKIT_SWAMP_DIR": "D:\\PersonalGit\\aikit\\swamp" } }
   ```

The rules catalog is per OS: `swamp/rules.windows.json` and `swamp/rules.linux.json`. The Linux one holds only the
build-output rules; add cache and temp rules for your own machine.

## Install

```
/plugin install ops@aikit
```
