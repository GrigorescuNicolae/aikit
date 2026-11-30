# Repository essentials

- Default to a patch version bump for plugin changes: `0.3.0` → `0.3.1`, not `0.4.0`. Use a minor or major bump only when the user explicitly requests it. Do not rewrite versions already released.
- Keep each changed plugin's `.claude-plugin/plugin.json` version equal to its entry in the root `.claude-plugin/marketplace.json`.
- Before committing, run `python3 -m unittest discover -s scripts`, `node --test scripts/test_factory_deliverable.mjs`, `python3 scripts/lint-skills.py`, `for p in plugins/*/; do claude plugin validate --strict "$p" || echo "FAILED: $p"; done` and `git diff --check`. Report failures and skipped checks honestly.
