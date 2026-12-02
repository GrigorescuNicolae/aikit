---
name: cleanup
description: >
  Free disk space with the disk-cleanup swamp workflow: scan a drive or folder
  for stale build output, caches and temp files, report the plan, and delete
  only what the user approves. Use when the user asks to clean a drive, free
  space, or remove old bin, obj or node_modules folders.
disable-model-invocation: true
argument-hint: "[drive or folder to clean; omit to be asked]"
license: MIT
---

# Cleanup

Run the `disk-cleanup` swamp workflow: a read-only scan, an approval gate, then a delete bound to the scanned plan.
The user does not review plans in the dashboard. You report the plan in chat and they decide there.

**Never approve or resume a run without the user's explicit answer to the plan you reported in this conversation.**
An earlier "yes", or a "yes" to a different plan, does not count.

Reply in the user's language.

## Setup

The workflow lives in the `swamp/` folder of the aikit clone, not in the installed plugin. `AIKIT_SWAMP_DIR` holds its
absolute path; pass it to every command as `--repo-dir`. If the variable is unset or the folder has no `.swamp.yaml`,
stop and tell the user to set it in the `env` block of `~/.claude/settings.json`.

The rules catalog is `rules.<os>.json` in that folder. If there is none for this OS, say so and stop: do not run with
another system's catalog.

## Process

1. **Root.** `$ARGUMENTS` names the drive or folder; ask when it is empty. Use the smallest root that covers the
   request.
2. **Scan.** It deletes nothing; a whole drive takes a couple of minutes.

   ```
   swamp workflow run disk-cleanup --repo-dir <dir> --input "root=<root>" --json
   ```

   Keep the run `id`. The run stops at the gate with status `suspended`.
3. **Read the plan.**

   ```
   swamp data query 'modelName == "disk-cleanup" && name == "plan-<run id>"' --repo-dir <dir> --select content --json
   ```

4. **Report it.** Total size; a table per rule with tier, item count and size; the largest items; size per repository
   or top folder. Point out anything that looks like work in progress, and for each tier choice say what it deletes
   and what that costs to rebuild. Write the full path list to a file when the user asks for it.
5. **Wait for the decision**, then act on exactly that:
   - Delete: approve, then resume with the chosen tiers and exclusions. `tiers` defaults to `safe`; `exclude` takes
     rule ids, item ids or paths.

     ```
     swamp workflow approve disk-cleanup approve --run <run id> --repo-dir <dir>
     swamp workflow resume disk-cleanup --run <run id> --repo-dir <dir> --input tiers=<safe|safe,confirm> --input exclude=<list>
     ```

   - Delete nothing: `swamp workflow reject disk-cleanup approve --run <run id> --repo-dir <dir>`.
6. **Report the outcome** from data `result-<run id>`: deleted, skipped by reason (excluded, changed since the scan,
   gone, protected), failed with the error, space freed. Check free space on the drive and give that number too.

A plan is used once. Deleting more after a clean needs a new scan.

## Changing what gets cleaned

Rules and protected paths are data in `rules.<os>.json`: `never` lists paths no rule may touch, each rule has a tier
(`safe` or `confirm`). Edit the catalog, then run the unit tests beside the extension before the next scan:

```
~/.swamp/deno/deno test --allow-all <dir>/extensions/behaviors/disk_cleanup_test.ts
```
