---
name: mermaid
disable-model-invocation: true
description: Author Mermaid diagrams (flowcharts, sequence, state, ER, class, mindmap, gantt) that render inline in Markdown — GitHub, Azure DevOps Wiki, VS Code preview — or export to PNG/SVG via mmdc. Sibling to /diagrams:d2; reach for Mermaid when the diagram lives inside Markdown, for d2 when you need a polished standalone raster. Use when the user wants a diagram/flowchart/concept map to embed in a doc, wiki, PR, or README, or mentions Mermaid.
argument-hint: "[what to diagram] (optionally: a diagram type, or inline | png | svg | both)"
allowed-tools: ["Bash(mmdc:*)", "Bash(npx:*)", "Bash(python3:*)", "Read", "Write", "Edit", "Glob"]
---

# Mermaid Diagrams

Write clean Mermaid source, deliver the ` ```mermaid ` block that renders **in place**,
and **visually verify** anything non-trivial by rendering a PNG first.

## Arguments

`$ARGUMENTS` is free prose describing what to diagram — read it the way the user wrote it,
not as a flag parser.

- **Subject:** everything in `$ARGUMENTS` is the system/process/concept to draw. If it's
  empty, fall back to the conversation; if there's still nothing to draw, ask.
- **Optional diagram type:** if the text names a type ("as a sequence diagram", "a mindmap
  of…", "state machine"), honor it. Otherwise pick the best type (see the vocabulary below).
- **Optional format:** `inline` (just the fenced block), `png`, `svg`, or `both`. **Default
  to `inline`** — that's the whole point of Mermaid. Always render a PNG *internally* first
  (the only way to catch a parse error and eyeball the layout), then keep only what was asked for.

## On invocation

Given the described subject, **produce a diagram** — don't just explain Mermaid. Follow the
Workflow at the bottom of this file.

## Mermaid or d2? (they're interchangeable — pick by surface)

Both plugins share this house style, so a diagram reads the same either way. Choose by **where
it will live**, not by preference:

| Reach for **Mermaid** when… | Reach for **d2** (`/diagrams:d2`) when… |
|---|---|
| It embeds in Markdown that renders Mermaid: **GitHub** (PR/issue/README), **GitLab**, **Obsidian**, **Azure DevOps Wiki**, **VS Code preview**, any `.md` doc | You need a **polished standalone PNG/SVG**: Word, slides, chat, email |
| You want it to **diff in git** and stay editable as text | It goes somewhere that renders HTML or images but not Mermaid (an issue tracker description, Word, email) — embed an `<img>` |
| A **quick concept sketch** for yourself (live VS Code preview, no render loop) | The layout is **dense/complex** and needs real control — ELK/TALA routing, precise containers, brand **icons** |
| The subject fits a **specialized type** Mermaid has and d2 lacks: sequence, state, ER, class, gantt, journey, mindmap, gitGraph | Peer nodes must be **pixel-uniform** and edges must be hand-untangled |

Rule of thumb: **Markdown-native surface → Mermaid. Standalone image or a non-Mermaid surface → d2.**
When unsure which surface, ask; don't guess and ship an unrenderable block.

## Quick start

```
%% render + verify:  mmdc -i diagram.mmd -o diagram.png -b white -s 3
flowchart TD
    start(["Start"]):::start --> check{"Valid?"}
    check -->|"Yes"| ok(["Saved"]):::success
    check -->|"No"| fix("Correct it") --> check
```

Save sources as `.mmd` in a `diagrams/` folder next to the doc that embeds them, with a
topic-based filename. Put a header `%%` comment with the render command at the top of every file.

## Hard rules (lessons that bite if ignored)

1. **The fenced block is the deliverable; the PNG is for verification.** Default output is the
   ` ```mermaid ` block ready to paste. Render a PNG only to *check* it (and to keep if the user
   asked for `png`/`svg`).
2. **ALWAYS read the rendered PNG for any non-trivial diagram** before handing it over — Mermaid
   auto-layout is usually clean but *will* overflow, clip labels, cross edges, or overlap on a
   dense flowchart. Check for: clipped/overrun labels, overlapping nodes, crossing edges, a
   label collision on tight sequence/state diagrams. If it's a mess, that's the signal to
   **split, change type, or switch to d2** — you can't nudge coordinates to save it. (Beware the
   thumbnail trap on big diagrams — see "Verifying large diagrams".)
3. **Emit the right fence for the target surface** (this is the #1 embedding failure):
   - **GitHub / VS Code / generic Markdown** → triple-backtick ` ```mermaid … ``` `.
   - **Azure DevOps Wiki** → colon fence `::: mermaid` … `:::` (backticks do **not** render in
     ADO Wiki).
   - **A surface that renders neither** (most issue-tracker descriptions, Word, email) → use
     `/diagrams:d2` to make a PNG and embed it as an image.
4. **Wrap every label in `"…"`.** Special chars — `()`, `[]`, `{}`, `:`, `;`, `#`, `&`, `<`,
   `>`, quotes — break the parser when bare. `A["Load (async)"]`, not `A[Load (async)]`.
   This one error accounts for most "won't render" cases.
5. **One diagram = one concern.** Keep flowcharts under ~15–20 nodes; past that, split into an
   overview + detail diagrams. A crammed chart is unreadable and
   auto-layout can't rescue it.

## Diagram-type vocabulary (pick the type before writing a line)

Mermaid's real advantage over d2 is breadth of *purpose-built* types. Choosing the right one
does most of the layout work for you.

| Intent | Type | Notes |
|---|---|---|
| Flow, process, architecture, decision tree | `flowchart TD` / `LR` | The workhorse. `TD` for flows, `LR` for pipelines. |
| Interactions/messages over time | `sequenceDiagram` | Mermaid's best type. `participant` fixes order; `alt`/`opt`/`loop`; `Note over`. |
| State machine / lifecycle | `stateDiagram-v2` | Always the `-v2` variant. `[*]` = start/end; composite states nest. |
| Data model / DB schema / relationships | `erDiagram` | Entities + cardinality (`||--o{`). |
| Classes / types / domain model | `classDiagram` | UML classes, fields, methods, inheritance. |
| Concept map, brainstorm, breakdown | `mindmap` | Great for *understanding a concept* — radial, indentation = hierarchy. |
| Timeline / roadmap / schedule | `gantt` or `timeline` | `gantt` for dated tasks, `timeline` for chronology. |
| Step-by-step user experience + sentiment | `journey` | Rows of steps with 1–5 satisfaction scores. |
| Branch/commit history | `gitGraph` | Visualize a branching strategy. |
| Light data viz | `pie`, `xychart-beta`, `quadrantChart` | Only for a quick inline stat — for real charts use a proper tool. |

If the subject spans types (a flow *and* its data model), make **two** diagrams.

## Syntax gotchas that bite (beyond rule 4)

- **`end` is reserved in flowcharts** — a bare node `end` breaks the parse. Capitalize
  (`End`), quote (`["end"]`), or give it a different id.
- **Node id vs label:** `id["Readable label"]` — keep ids short/ASCII (`svc`, `db1`), put the
  human text (any language, it renders in a browser font) in the quoted label.
- **Multi-line labels use `<br/>`, not `\n`** — unlike the d2 command, a literal `\n` renders as
  the characters `\n`. Wrap the whole label in quotes: `A["First line<br/>second line"]` (verified).
- **Comments are `%%`** on their own line. Init directives use `%%{ … }%%`.
- **Sequence diagrams:** declare `participant`s up front to control column order; use
  `alt/else`, `opt`, `loop`, `par` blocks and `Note over A,B:` — don't fake them with stray
  arrows.
- **`stateDiagram-v2`, not `stateDiagram`;** prefer `flowchart` over the legacy `graph`.
- **Edge-label pipes:** `A -->|"Yes"| B` — quote the label if it has spaces/specials, and use a
  **single space** after the closing `|` (a stray double space — `A -->|"Yes"|  B` — breaks the
  parser with `Expecting … got 'SPACE'`; verified). Same for the arrow: `A --> B`, not `A -->  B`.
- **Diacritics render inline** (browser font) — unlike the d2 raster, you don't need to strip
  them. Keep node **ids** ASCII, labels can use diacritics.

## Layout control (you have a little — use it before giving up)

- **`direction`:** `TD`/`TB` top-down, `LR` left-right, `BT`/`RL` for the reverse. Choose the
  one that lets edges flow one way.
- **`subgraph "Group" … end`** groups related nodes into a labelled container — the main tool
  for taming a busy flowchart. Give each subgraph its own concern.
- **Declaration order matters** — declare nodes in flow order so auto-layout places them along
  the path.
- **Lead with the ELK renderer for any tree/hierarchy or flowchart past ~8 nodes** — don't wait
  for the default (dagre) to tangle. Add this as the first line after the header comment (same
  engine the d2 command insists on; needs a recent mermaid/mmdc):
  ```
  %%{init: {"flowchart": {"defaultRenderer": "elk"}}}%%
  ```
- **The tangle that bites: one node expands to children while its siblings don't** (e.g. a
  marketplace where only *one* plugin is drilled into). Dagre routes the long parent→child edges
  *up past the un-expanded siblings*, so an edge reads as if it belongs to the wrong node
  (verified — the default renderer did exactly this, ELK fixed it in one pass). Fixes, in order:
  switch to ELK; wrap the expanded node's children in a `subgraph`; or declare the expanded
  branch last so its children sit nearest it.
- **When layout still won't cooperate:** don't grind — Mermaid gives no coordinate control.
  Split the diagram, switch type, or hand it to `/diagrams:d2`.

## Shape & color vocabulary (matches the d2 palette — keep both tools consistent)

Apply the shared semantic palette with a `classDef` block so a Mermaid diagram and its d2
sibling look like the same family. Node shape carries role; `classDef` carries color.

```
flowchart TD
    a(["Start / input"]):::start
    b["Step / process"]:::start
    c{"Decision"}:::decision
    d[["Sub-procedure"]]:::decision
    e[("Database")]:::store
    f(["Success / done"]):::success
    g(["Error / abort"]):::error

    classDef start    fill:#eaf2ff,stroke:#2471a3,color:#1b2a3a;
    classDef decision fill:#fff2cc,stroke:#b7950b,color:#3a2f0b;
    classDef store    fill:#d6e8ff,stroke:#2471a3,color:#1b2a3a;
    classDef success  fill:#d6ffd9,stroke:#1e8449,color:#0e3d24;
    classDef error    fill:#ffd9d9,stroke:#c0392b,color:#4a1414;
```

Shape cheatsheet: `([oval])` start/end, `[rect]` step, `{diamond}` decision, `[[subroutine]]`
procedure, `[(cylinder)]` database, `((circle))` junction, `>flag]` note/tag. Apply a class
with the `:::className` suffix on the node, or `class id1,id2 className` on its own line.

## Text economy — a node is a name, not documentation

See **Text economy** in `${CLAUDE_PLUGIN_ROOT}/CONVENTIONS.md`. Short intent phrase per
node, one idea per node, identifier formats in a legend rather than a node body.

## Embedding — the fences, concretely

**GitHub / VS Code / any `.md`:**
````
```mermaid
flowchart TD
    a["…"] --> b["…"]
```
````

**Azure DevOps Wiki** (backticks won't render — use the colon fence):
```
::: mermaid
flowchart TD
    a["…"] --> b["…"]
:::
```

**A surface that doesn't render Mermaid** (most issue-tracker descriptions, Word, email): generate
a PNG via `/diagrams:d2` and embed it as an image.

## Rendering & verification (mmdc)

1. **Check the CLI first:** `mmdc --version`. If missing, either use `npx -p @mermaid-js/mermaid-cli mmdc …`
   or give the install hint (`npm install -g @mermaid-js/mermaid-cli`) — don't fail mid-render.
2. **Validate + render to PNG to verify:**
   ```
   mmdc -i diagram.mmd -o diagram.png -b white -s 3
   ```
   - `-s 3` renders at 3× for a crisp raster; `-b white` (or `-b transparent`) sets background.
   - SVG for zoom/embed: `mmdc -i diagram.mmd -o diagram.svg`.
   - Theme via `-t default|neutral|dark|forest` if the user wants one.
   - If render dies with `Could not find chrome-headless-shell`, mmdc's browser was never
     downloaded (common with a fresh `npx` cache). Ask before fetching it (~100 MB), then run
     `npx puppeteer browsers install chrome-headless-shell` and render again.
   - If render dies on a sandbox/Chromium error, pass a puppeteer config with `--no-sandbox`:
     `mmdc -i d.mmd -o d.png -p puppeteer-config.json` where the JSON is
     `{"args":["--no-sandbox"]}`.
3. **Read the PNG** and fix any clipped label, overlap, edge crossing, or overrun. Re-render
   until clean. Then keep only the artifact(s) the user asked for — for `inline` (the default),
   the deliverable is the ` ```mermaid ` block; delete the throwaway PNG.

### Verifying large diagrams

A downscaled thumbnail hides exactly the defects you are looking for. See
**Verifying large diagrams** in `${CLAUDE_PLUGIN_ROOT}/CONVENTIONS.md` for the
crop-helper invocation and what to inspect.

## Workflow

1. Decide the **surface** (Mermaid-native vs d2/PNG). Route away early if the surface can't render Mermaid.
2. Pick the **diagram type** from the vocabulary; sketch nodes/edges in flow order.
3. Author the `.mmd`: header `%%` comment with the render command, quoted labels, `classDef`
   palette block, subgraphs for grouping, ELK renderer if it's a big flowchart.
4. **Validate + render a PNG** with `mmdc` — **never skipped, even for a 5-node diagram.**
   The render is how you catch *syntax* errors (a stray double space, an unquoted label, a
   reserved word) and those don't scale with node count — a trivial test failed to parse here
   for exactly this reason. On a tiny diagram you may skip scrutinising the *layout*, not the
   render itself.
5. **Read the PNG** (full-res via `crop-verify.py` if large); fix overlaps / crossings /
   clipped labels / over-stuffed nodes. Re-render until clean.
6. Deliver: emit the ` ```mermaid ` (or `::: mermaid` for ADO Wiki) block; keep PNG/SVG only if
   requested. If the layout never converged, split the diagram or hand it to `/diagrams:d2`.
