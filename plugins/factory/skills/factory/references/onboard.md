# /factory onboard

One-time setup in the current repo. Interactive. Re-running it checks and repairs.

One `AskUserQuestion` per step, recommended option first and labelled `(Recommended)`. Before
each question, one line of what you found. Nothing in the repo is written until step 6.

## 1 · Checks

Run each; fix what you can, ask only for what needs the user.

| Check | How | When it fails |
|---|---|---|
| git repo with an `origin` on GitHub | `git remote get-url origin` | stop: factory needs a GitHub repo |
| gh signed in | `gh auth status` | ask the user to run `! gh auth login` |
| gh has the `project` scope | `gh auth status` lists `project` among the token scopes | ask the user to run `! gh auth refresh -s project,read:project` |
| engineering and productivity plugins | installed skill metadata includes `engineering:tdd` and `productivity:grilling` (do not invoke an interview or a user-only skill as a presence check) | tell the user: `/plugin install engineering@aikit` and `productivity@aikit` |
| dynamic workflows on | the Workflow tool is available in this session | tell the user to turn on Dynamic workflows in `/config` |
| clean tree | `git status --porcelain` empty | warn only; runs need it clean |

## 2 · Board

`factory-board list --owner <owner>` ranks the owner's projects by how many factory columns
they already have. Owner = the repo's owner unless the user says otherwise.

Ask: create a new board (Recommended when none has 4+ matching columns), or use one of the
top three. Then:

- new: `factory-board create "<repo name> factory" --owner <owner> --repo <owner/name>`
  (creates the project, links it to the repo, adds the 7 columns and the labels);
- existing: write a temporary config with its number, then `factory-board ensure`. Existing
  columns and every card's status are kept; only missing columns are added.

## 3 · Branch

Default: the branch `origin/HEAD` points at (`git symbolic-ref --short refs/remotes/origin/HEAD`).
Ask only when a `staging`, `develop` or `dev` branch also exists.

## 4 · Settings

One question with the defaults shown: model tier (`medium`), adversarial review
(`non-trivial`, threshold 70), PR size cap (400 lines). "Keep the defaults" is the
recommended answer. `owner_login` = `gh api user -q .login`. `timezone` = the machine's
(`timedatectl show -p Timezone --value`, or `readlink /etc/localtime`).

## 5 · Permissions

Lane agents run in the background and stall on every permission prompt. Offer to add these to
the project's `.claude/settings.json` → `permissions.allow`, shown as a diff first:

```
"Bash(gh issue:*)", "Bash(gh pr:*)", "Bash(gh label:*)", "Bash(gh api:*)",
"Bash(git worktree:*)", "Bash(git fetch:*)", "Bash(git checkout:*)", "Bash(git switch:*)",
"Bash(git add:*)", "Bash(git commit:*)", "Bash(git push:*)", "Bash(git pull:*)",
"Bash(git log:*)", "Bash(git diff:*)", "Bash(git blame:*)", "Bash(git merge-base:*)",
"Bash(factory-board:*)", "Bash(factory-plan:*)", "Bash(factory-preflight:*)", "Bash(factory-pr-body:*)",
"Workflow(factory:factory-wave)"
```

plus the repo's own test and build commands, read from `package.json` scripts,
`pyproject.toml`, `Makefile` or the CI config (for example `"Bash(npm test:*)"`). Never add
`gh pr merge` or `git push --force`.

## 6 · Review and write

Show every answer in one table. Ask "Write everything?" (Recommended) or "Change something".
On yes:

1. `.claude/factory/config.json` (format: `${CLAUDE_PLUGIN_ROOT}/skills/factory/references/config.md`).
2. `.gitignore` lines: `.claude/factory/cache/`, `.claude/factory/run.lock`, `.claude/worktrees/`.
3. The permissions diff, if accepted.
4. Self-check: `factory-board items` succeeds; `gh label list` has `qa`, `bug`, `feature`, `merge-ready`.

End with: the board URL, and next steps: add issues in the ticket format
(`${CLAUDE_PLUGIN_ROOT}/references/ticket-format.md`), move them to Ready, `/factory lint`, `/factory run`.
