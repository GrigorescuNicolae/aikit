# engineering

Engineering discipline skills.

| Skill | Kind | What it does |
|-------|------|--------------|
| `diagnosing-bugs` | automatic | For hard bugs and regressions. Builds a tight, red-capable feedback loop (failing test, curl, script) *before* any hypothesis, then minimises, ranks falsifiable hypotheses, instruments, fixes with a regression test, and cleans up. Fires when you report something broken, failing or slow. |
| `prototype` | automatic | Throwaway code that answers a design question. Logic questions get one shareable HTML file that drives the state model; UI questions get several radically different variants on one route, switchable from a floating bar. |
| `/retro` | typed | Retrospective over this session, a past session (`session <id>`, from the local logs), a PR (`pr <number>`, via `gh`) or the last `week`. Turns what had to be corrected or said twice into the cheapest durable fix: a lint/test/hook check, a written convention, or a one-line `CLAUDE.md` pointer, and flags steering lines that change nothing. |
| `/implement` | typed | Implements a spec or ticket: fetches the ticket, works test-first through `tdd` at agreed seams, typechecks and runs single tests as it goes, the full suite at the end. |
| `/to-spec` | typed | Turns what was already discussed into a spec (problem, solution, user stories, implementation and testing decisions, out of scope) and publishes it as a GitHub issue. No interview. |
| `to-tickets` | automatic or typed | Drafts independently useful, verifiable, integrable vertical slices with dependencies. Confirms tracker mapping and writes before publication; factory mode returns local drafts for root approval, including additive parent updates, children and native relations. |
| `tdd` | automatic | Red → green. What a good test is (behaviour through public interfaces), where tests go, mocking only at system boundaries, the anti-patterns. |
| `codebase-design` | automatic | Shared vocabulary for deep modules: module, interface, depth, seam, adapter, leverage, locality. For designing or deepening an interface and choosing where a seam goes. |
| `code-review` | automatic | Two-axis review of a branch since a fixed point: Standards (repo docs plus a Fowler smell baseline) and Spec (the originating issue), in parallel sub-agents, side by side. |
| `verification-before-completion` | automatic | Before any "done", "fixed" or "passing" claim, and before commit or PR: name the command that proves it, run it fresh, read the output, then claim with the evidence. |
| `ponytail` | automatic | The smallest complete change for a coding task: does it need to exist, already in the codebase, stdlib, installed dependency, one line, then the minimum. Never cuts validation, security or data-loss protection. Levels `lite`, `full` (default), `ultra`. |
| `ponytail-review` | automatic | Review a change in the order correct, safe, holds under load, tested, fast, lean. Every finding needs a concrete failing case. |
| `/ponytail-audit` | typed | The same review over a whole repo or folder, ranked. Report only. |
| `/ponytail-debt` | typed | Collects `shortcut:` comments into a ledger and tags the ones with no upgrade trigger. |

The automatic skills load only their description into each session and engage when the
work matches; name one to force it.

`diagnosing-bugs`, `prototype`, `/retro`, `/implement`, `/to-spec`, `/to-tickets`, `tdd`, `codebase-design` and `code-review` come from [mattpocock/skills](https://github.com/mattpocock/skills) (MIT), tracked
in `vendor.json`. `diagnosing-bugs` and `prototype` are verbatim upstream (only the HITL
script path is made plugin-relative), so `python3 scripts/vendor-sync.py merge <name>` pulls
new releases; `/retro` is adapted (GitHub instead of Azure DevOps, any language) and is ported by hand.
`implement`, `tdd` and `codebase-design` are verbatim; `code-review` and `to-spec` use
GitHub Issues through `gh`. `to-tickets` supports the configured tracker and factory draft-only
mode; slice size follows independently verifiable/integrable outcomes, not context windows.
Its automatic invocation does not authorize external writes. `/implement` remains manual.

The four `ponytail*` skills come from [DietrichGebert/ponytail](https://github.com/DietrichGebert/ponytail)
(MIT, `LICENSE-ponytail`), tracked in `vendor.json`. Only the skills are taken, not the
plugin's hooks: upstream injects its rules into every session and subagent, here they load
only when used: `ponytail` and `ponytail-review` are automatic (their description is in
context, the body loads when the work matches), `/ponytail-audit` and `/ponytail-debt` are typed.
Edits against upstream are small so `merge` still applies: `disable-model-invocation: true` on the
two typed ones, and the "active for the whole session / stop ponytail" wording removed.

`verification-before-completion` comes from [obra/superpowers](https://github.com/obra/superpowers)
(MIT, `LICENSE-superpowers`), verbatim, tracked in `vendor.json`.

## Install

```
/plugin install engineering@aikit
```
