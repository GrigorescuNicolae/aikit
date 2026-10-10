# engineering

Engineering discipline skills.

| Skill | Kind | What it does |
|-------|------|--------------|
| `diagnosing-bugs` | automatic | For hard bugs and regressions. Builds a tight, red-capable feedback loop (failing test, curl, script) *before* any hypothesis, then minimises, ranks falsifiable hypotheses, instruments, fixes with a regression test, and cleans up. Fires when you report something broken, failing or slow. |
| `prototype` | automatic | Throwaway code that answers a design question. Logic questions get one shareable HTML file that drives the state model; UI questions get several radically different variants on one route, switchable from a floating bar. |
| `/retro` | typed | Retrospective over this session, a PR (`pr <number>`, via `gh`) or the last `week`. Turns what had to be corrected or said twice into the cheapest durable fix: a lint/test/hook check, a written convention, or a one-line `CLAUDE.md` pointer. |

The automatic skills load only their description into each session and engage when the
work matches; name one to force it.

All three come from [mattpocock/skills](https://github.com/mattpocock/skills) (MIT), tracked
in `vendor.json`. `diagnosing-bugs` and `prototype` are verbatim upstream (only the HITL
script path is made plugin-relative), so `python3 scripts/vendor-sync.py merge <name>` pulls
new releases; `/retro` is adapted (GitHub instead of Azure DevOps, any language) and is ported by hand.

## Install

```
/plugin install engineering@aikit
```
