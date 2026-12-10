# vendor-workbench

A developer-only Claude Code mod. `/vendor` opens a compact pane in the aikit checkout: a table
of vendored skills with the ones that have upstream changes first, and a detail box for the
selected skill. Two buttons:

- **Check for updates**: the only network fetch.
- **Port**: takes the selected skill's upstream change into our copy. A `merge`-mode skill gets
  a 3-way merge first; when that conflicts or leaves skill-lint findings in our copy (say, a
  file upstream dropped that our text still links to), and always for a `watch`-mode skill (our
  own rewrite), a Sonnet subagent applies the change's intent in our wording, runs the skill lint
  and answers PORTED, NOTHING or FAILED. On success the upstream SHA advances and the plugin
  gets one patch bump against origin/main, all left uncommitted, with the agent's note and the
  local diff in the pane. NOTHING only advances the SHA. A failure reverts the skill and leaves
  the SHA alone. Port refuses a skill that already has uncommitted changes, so every port can be
  undone with one `git checkout`.

Selecting a skill shows its upstream diff as word-level edits under their Markdown section;
past 18 changed lines Haiku summarizes it above. Close the pane with Escape, the Close button,
or the frame's ×. It does nothing on session startup and refuses use outside the aikit
repository. The workbench invokes `../../scripts/vendor-sync.py`, which remains the source of
truth and works on its own in a terminal (`merge`, `skip`, `ported`, `diff`).

Install **only on the development machine** with `/plugin install vendor-workbench@aikit`.
Its marketplace listing makes it available elsewhere but never installs it there.
