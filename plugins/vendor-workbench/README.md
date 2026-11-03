# vendor-workbench

A developer-only Claude Code mod. `/vendor` opens a compact pane in the aikit checkout: a table
of vendored skills with the ones that have upstream changes first, and a detail box for the
selected skill. Selecting a skill with changes loads its diff as a readable view (word-level
edits under their Markdown section; **Raw diff** shows the patch). **Check for updates** is the
only network fetch; **Apply update** (merge), **Mark as reviewed** (skip) and **Lint skills**.
Close it with Escape, the Close button, or the frame’s ×. It does nothing on session startup, refuses use outside the aikit repository, and
always shows Apply update and Mark as reviewed for a skill with upstream changes (with a warning when the diff is only partly shown) and asks for confirmation before either. The workbench invokes
`../../scripts/vendor-sync.py` and `../../scripts/lint-skills.py`; those remain the
source of truth and work independently in a terminal or CI.

Install **only on the development machine** with `/plugin install vendor-workbench@aikit`.
Its marketplace listing makes it available elsewhere but never installs it there.
If a merge reports conflicts or unhandled additions/deletions, the recorded upstream
SHA does not advance. Resolve the files manually and reconcile the SHA with care;
never assume the workbench has marked a partial merge complete.
