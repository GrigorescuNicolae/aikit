---
name: d2
disable-model-invocation: true
description: Author D2 diagrams (flowcharts, architecture, sequence, SQL schemas, UML classes) and render them to PNG + SVG with battle-tested conventions — TALA layout (ELK/dagre when they fit better), verified Iconify icons, no icon/text overlap, a semantic color palette. Use when the user wants a diagram, flowchart, or architecture/flow visual, mentions D2/d2lang, or asks to render/diagram a process.
argument-hint: "[what to diagram] (optionally mention png | svg | both)"
allowed-tools: ["Bash(d2:*)", "Bash(curl:*)", "Bash(python3:*)", "Read", "Write", "Edit", "Glob"]
---

# D2 Diagrams

Write clean `.d2` source, render it, then **always visually verify the PNG**.

## Arguments

`$ARGUMENTS` is free text describing what to diagram. It's plain prose, **not** a flag
parser — read it the way the user wrote it.

- **Subject:** everything in `$ARGUMENTS` is the system/process/flow to draw. If it's
  empty, fall back to the surrounding conversation; if there's still nothing to draw, ask.
- **Optional format:** `png`, `svg`, or `both` if the text mentions one (e.g. "…, svg only").
  **Default to `both`.** See hard rule 3 for why the PNG is rendered either way.

## On invocation

Given the user's described system, process, or flow (from `$ARGUMENTS`), **produce a
diagram** — don't just explain D2.

1. **Check the CLI first:** run `d2 --version`. This skill needs **v0.10+** (bundled TALA,
   `validate --warn`, `sequence-diagram`/`sql-table` spellings). If it's missing or older, stop
   and give the install/upgrade hint (`winget upgrade Terrastruct.D2` / `brew upgrade d2` /
   `pacman -S d2` / `curl -fsSL https://d2lang.com/install.sh | sh -s --`) instead of failing
   mid-render.
2. **Clarify only if blocking:** if it's unclear *what* to diagram or *where* to save, ask.
   Otherwise default to a `diagrams/` folder next to the relevant doc, with a topic-based
   filename.
3. **One diagram = one concern.** If the subject spans several concerns (overview vs. a
   sub-procedure vs. an access path), produce multiple focused diagrams rather than one
   crammed mega-diagram — it reads better and avoids edge crossings.
4. Author the `.d2`, render PNG **and** SVG, then **verify the PNG** (see Workflow).

## Diagram types — what d2 is for

| Intent | d2 construct |
|---|---|
| Flow, process, architecture, deployment | containers + edges (default) |
| Messages over time | `shape: sequence-diagram`, `shape: edge-group` for alt/retry blocks; declare **all** actors first |
| Physical DB schema / ER | `shape: sql-table`, column-to-column FK edges (`orders.customer_id -> customers.id`) |
| UML class | `shape: class` |
| Unordered peer catalog | container with `grid-columns` / `grid-rows` |
| Overview + drill-down | root board + `layers.<name>`, linked with `link: layers.<name>` |

**Not d2:** state machines, gantt, timeline, mindmap, gitGraph, journey → `/diagrams:mermaid`.
Bar/line/scatter charts → a charting tool. A list → a Markdown table.

## Quick start

```
d2 validate --warn unmatched-glob --warn overwritten-style diagram.d2
d2 --layout tala diagram.d2 diagram.png
d2 --layout tala diagram.d2 diagram.svg
```

Save sources in a `diagrams/` folder next to the doc that links them. Put a header
comment with the render command at the top of every `.d2` file.

## Hard rules (lessons that bite if ignored)

1. **TALA by default; embed the engine** in the file so re-renders stay consistent:
   ```
   vars: { d2-config: { layout-engine: tala } }
   ```
   | Engine | Use when |
   |---|---|
   | `tala` (default) | Container-heavy architecture, nested groups. Per-container `direction` and `near: <other shape>` work **only** here. |
   | `elk` | TALA flips the flow on a symmetric/bidirectional graph, strict left-to-right order matters, or > 100 nodes. The recipes in [UNTANGLING.md](UNTANGLING.md) were verified on ELK. |
   | `dagre` | Small flat DAG, fastest. No container `width`/`height`, no ancestor-to-descendant edges. |
2. **ALWAYS Read the rendered PNG after generating it.** Check for:
   - a **thin strip** (aspect ratio > 3:1) — see **Size budget** in `${CLAUDE_PLUGIN_ROOT}/CONVENTIONS.md`;
   - icon/text overlap, clipped or orphaned labels, collisions;
   - edge crossings, edges routed *through* node bodies, dented borders;
   - **equal-loudness clutter** — nothing stands out, every node shouts;
   - broken icons (an empty box where a logo should be).

   Never hand a diagram over unseen — re-render until clean. **Beware the thumbnail
   trap:** a large diagram is downscaled when viewed whole and looks clean even when it isn't —
   verify big diagrams at full resolution (Workflow → "Verifying large diagrams").
3. **PNG + SVG**: PNG for chat/PR/Word, SVG for zoom/markdown embed. Render both by
   default; render only PNG or only SVG if the user asked for one in `$ARGUMENTS` — but
   always render the PNG internally so you can verify it (rule 2).
4. **Verify every icon URL before rendering** — never guess one. D2 fetches the SVG from
   Iconify at compile time and embeds it. `curl -sfI <url> >/dev/null || echo "missing: <url>"`
   (Iconify answers 404 for an unknown name). Replace a missing icon from the search, or drop
   it; if offline, drop icons rather than block the render.
5. **Avoid crossing edges** — line intersections read as messy. Minimize them by:
   declaring nodes in flow order, keeping each branch on its own side (don't let a "NO"
   branch cut back across a "YES" branch), routing related nodes into containers, and
   choosing the `direction` that lets edges flow one way. When verifying the PNG, treat a
   crossing as a defect: reorder nodes / re-anchor edges and re-render until they're gone.
   The two worst tangles get their own section below — read it.

## Untangling edges

When the PNG shows an edge crossing, an edge routed **through** a node body, a dented
border, or a many-to-many bundle — read [UNTANGLING.md](UNTANGLING.md) for the repair
recipes and when to stop nudging. A clean render doesn't need it.

## Icons (Iconify)

**Rule: if the thing has a standard icon, use the standard icon.** For any named
technology, library, framework, product, or cloud resource (Azure/AWS/GCP service,
SQL Server, .NET, Redis, Docker, Kafka, React, …), use its **official brand logo** —
never a generic glyph. Recognizable icons make the diagram readable at a glance.
**Two different notations — don't mix them up.** The `set:name` colon form (e.g.
`logos:redis`) is the **search ID** you see on https://icon-sets.iconify.design — it is *not*
a value D2 accepts. In the `.d2` file D2 only takes the **URL form**, which always uses
**slashes**:
```
icon: https://api.iconify.design/<set>/<name>.svg?height=auto   # e.g. .../logos/redis.svg?height=auto
```
So: look the icon up by its colon ID, then write it into the file as a slash URL.
**Always append `?height=auto`.** Iconify serves `width="1em"` by default and D2's PNG
renderer rejects `em` sizes (`element <svg> has invalid width`, verified on v0.10.1);
`?height=auto` makes Iconify emit pixel sizes. The SVG output renders either way, so the
failure only shows up on the PNG.

Good Iconify sets for brands (search IDs shown in colon form):

- `logos:` — brand/product logos, e.g. `logos:microsoft-sql-server`, `logos:redis`,
  `logos:docker`, `logos:aws-s3`, `logos:microsoft-azure`, `logos:dotnet`.
- `devicon:` — dev languages/tools, e.g. `devicon:microsoftsqlserver`, `devicon:dotnetcore`.
- `skill-icons:` / dedicated Azure & AWS icon sets for cloud resources.

Use generic **`mdi:`** only for abstract nodes that have no brand — steps, decisions,
generic DB/file/report, start/stop terminals. E.g. `mdi:database-remove`, `mdi:shield-check`,
`mdi:package-variant-closed`, `mdi:file-chart`, `mdi:check-circle`, `mdi:cancel`,
`mdi:calendar-clock` → in the file as `https://api.iconify.design/mdi/shield-check.svg?height=auto`.

### The icon ↔ text overlap rule (the #1 gotcha)

**On TALA** (verified on v0.10.1) the engine picks where the label goes:

- `rectangle`, `cylinder`, `page`, containers **with a generous explicit `height`** (~`170`
  for a 2-line label + icon, ~`200` for a cylinder) → label inside at the top, icon below it.
  Clean.
- **Without that height**, TALA moves the label **outside, under the shape** — and an edge
  leaving downward cuts straight through it. Fix with `height`, not with `label.near`.
- `diamond` and `oval` → label **outside, above** the shape, icon centered inside. Clean,
  unless an edge enters through the top; then reorder or change `direction`.
- **Icons on containers** sit ~5px above the first child and read as touching (verified;
  `icon.near: top-left` is worse). Put brand icons on **leaf** nodes; give a container an
  icon only if it has no children near the top.
- **Don't use `label.near` / `icon.near`** to fix placement: `label.near: top-center` on a
  cylinder or diamond throws the **icon** outside the shape (verified), `icon.near: center`
  is invalid, and `icon.near: outside-*` leaves the icon orphaned.

**On ELK** the label always stays inside, stacked above the icon:

- In `rectangle`, `page`, `cylinder`, and container shapes → no overlap **as long as you
  don't force a too-small `height`** (a 2-line label + brand icon needs ~`170` tall, not
  `110`). When you size icon boxes for uniformity, size them *generously*.
- In `diamond` and `oval` (and any tight shape), the icon and label crowd/touch unless the
  shape has vertical room. **Height is the lever, not width** — a
  wide-but-short oval still crams them (verified: a `320x120` "Stage start" oval touches its
  play icon; `320x200` separates cleanly). Keep the icon **inside** and give the shape real
  height:
  ```
  gate: "Safety gate:\nbackup confirmed?" {
    shape: diamond
    icon: https://api.iconify.design/mdi/shield-check.svg?height=auto
    width: 440
    height: 260
  }
  ```
  Rough sizes **when both a label and an icon are present**: diamond ~`440x260` / `380x240`,
  oval ~`340x220`, start/stop terminal oval ~`300x200` (**not** ~180 tall — that's the height
  that crams them). If a node has only a label *or* only an icon, the tight sizes are fine.

## Shape & color vocabulary

| Role | shape | fill / stroke |
|---|---|---|
| Start / input | `oval` | `#eaf2ff` |
| Step / process | `rectangle` | `#eaf2ff` |
| Decision | `diamond` | `#fff2cc` / `#b7950b` |
| Procedure / hexagon step | `hexagon` | `#fff2cc` / `#b7950b` |
| Database | `cylinder` | per state |
| File / backup / artifact | `page` | — |
| Binaries / package | `package` | — |
| Report / manifest | `document` | — |
| Storage / grouping | container | `#d6e8ff` / `#2471a3` |
| Success / done | `oval`/`cylinder` | `#d6ffd9` / `#1e8449` |
| Error / abort | `oval` | `#ffd9d9` / `#c0392b` |

## Text economy — a node is a name, not documentation

See **Text economy** in `${CLAUDE_PLUGIN_ROOT}/CONVENTIONS.md`. Short intent phrase per
node, one idea per node, identifier formats in a legend rather than a node body.

## Uniformity & alignment — peer nodes must match

Sibling nodes that play the **same role** in the **same container** (two deploy targets,
three pipelines, four queues) must look identical: same `width`, same `height`, aligned on a
shared axis. The layout engine auto-sizes every box to fit its own label, so peers come out ragged and
unaligned by default — a human would never leave them that way. **Override the defaults.**

- **Give peers explicit equal `width`/`height`.** Pick one size that fits the longest label
  and apply it to every sibling so the boxes are uniform, not text-hugging:
  ```
  deploy: "build-CD deploy targets" {
    demo:  "Demo env"   { width: 200; height: 80 }
    uat:   "RM-UAT VM"  { width: 200; height: 80 }
  }
  ```
- **Align them with a grid.** For a clean aligned stack/row with even gaps, lay the
  container out as a grid instead of letting the engine place children freely:
  ```
  pipelines: "Build pipelines (CI)" {
    grid-columns: 1   # or grid-rows: N for a row; sets one shared axis
    grid-gap: 40
    cd:  "build-CD"  { width: 240; height: 70 }
    ci:  "build-CI"  { width: 240; height: 70 }
    dev: "build-dev" { width: 240; height: 70 }
  }
  ```
  A grid container equalizes spacing and snaps children to a common edge — exactly the
  tidy-stack look. (Grid is a per-container layout; the rest of the diagram keeps the engine.)
  Grids are for **unordered** peers — never grid an ordered, edge-heavy pipeline.
- **Same role → same shape, fill, and size.** If two nodes differ only in label, the only
  thing that should differ in the render is the label.
- **A row of siblings shares a baseline.** Peers laid out horizontally must align on a
  common top *and* bottom edge — no box riding high while its neighbour sits low. Icons make
  this worse (an icon box auto-grows taller), so fix the `height` on every peer in the row.
  `grid-rows: 1` lays them in one aligned row; equal `width`/`height` keeps the baseline flat.

## Conventions

- **Title** as a markdown block, centered:
  ```
  title: |md
    # Title
    ## Subtitle
  | { near: top-center }
  ```
- **Legend** for key-formats / identifiers that don't belong in a node (see "Text economy") —
  a markdown block pinned in a corner:
  ```
  legend: |md
    **Redis keys**
    - `__fc:appsettings:{tenant}` — shared tag
    - `wcf:appsettings:{tenant}:{key}` — per-key entry
  | { near: bottom-right }
  ```
- `direction: down` for flowcharts, `direction: right` for left-to-right flows.
- Multi-line labels with `\n`.
- **Edge labels short** (`yes`/`no`, `1. backup`, a gating `flag = true`) — keep even
  conditions to a few words; long labels clutter and push edges into crossings.
- Keep label text **ASCII** (no diacritics) to avoid font-glyph issues in the raster.
- One attribute per line inside shape blocks; group `style.fill` / `style.stroke` together.

## Syntax that bites (v0.10+)

| Mistake | Why it fails | Fix |
|---|---|---|
| `api.v2 -> db` | `.` nests containers | `"api.v2" -> db` |
| `nginx:1.25 -> app` | `:` starts a label | `"nginx:1.25" -> app` |
| `a -> b: GET /u/{id}` | `{` opens a map | `a -> b: "GET /u/{id}"` |
| `a: C# service` | `#` starts a comment | `a: "C# service"` |
| `direction: LR` / `subgraph` | Mermaid syntax | `direction: right` / `grp: { … }` |
| `shape: database` | not a shape | `shape: cylinder` |
| `fill: red` | missing `style.` | `style.fill: red` |
| `sequence_diagram`, `sql_table`, `theme-id` | pre-v0.10 spellings | `sequence-diagram`, `sql-table`, `vars.d2-config.theme` |
| repeating `a -> b` to restyle it | creates a **second** edge | `(a -> b)[0].style.stroke: …` |

Plain ids (`a-z0-9_-`), quoted labels. Declare containers before connecting into them and
reference nested shapes by full path (`core.orders`).

## What D2 cannot do — don't spend retries on it

- A shape in **two overlapping containers** (no Venn) → one shared node outside both.
- An edge attached **to another edge** → insert a small junction node.
- Arbitrary **edge ports** on normal shapes (only `sql-table` columns have them); grid
  `colspan`/`rowspan`.

## Workflow

1. Pick the type (table above), direction and shapes; sketch nodes and edges within the
   **Size budget** in `${CLAUDE_PLUGIN_ROOT}/CONVENTIONS.md`.
2. Add the `vars` layout-engine block and a header comment with the render command.
3. Add icons and **verify each URL** (hard rule 4); size up diamonds/ovals with explicit `width`/`height`.
4. **Validate before rendering** —
   `d2 validate --warn unmatched-glob --warn overwritten-style diagram.d2` catches syntax
   errors, globs that match nothing and overwritten styles in milliseconds. It does **not**
   catch a misspelled `class:` name (verified) — that node just renders unstyled, so check
   class names by eye.
5. **Lint the geometry** — render the SVG and run
   `python3 "${CLAUDE_PLUGIN_ROOT}/bin/d2-lint.py" diagram.svg`. It reports, by d2 id, edges
   through shapes, edges cutting a label, icon/label overlap, edge crossings and a > 3:1
   strip. Fix each finding and re-run until it prints `clean`.
6. Render the PNG and **read it at full resolution** (see below). The linter estimates label
   widths, so it is not a substitute for looking: fix everything hard rule 2 lists and
   re-render until clean.
7. `d2 fmt diagram.d2`, then render the final artifact(s): PNG **and** SVG by default, or only
   the format requested in `$ARGUMENTS`. Keep the `.d2` source next to them.

### Verifying large diagrams

A downscaled thumbnail hides exactly the defects you are looking for. See
**Verifying large diagrams** in `${CLAUDE_PLUGIN_ROOT}/CONVENTIONS.md` for the
crop-helper invocation and what to inspect.

### When to stop nudging

Re-rendering with slightly different `width`/`height`/`grid-gap` is the slow way out of a bad
layout — it rarely fixes a *topology* problem (through-node edges, fan-in climbs, containers
the engine won't stack). **After ~3 re-renders that don't converge, stop tuning sizes and change the
structure instead:**

- Switch engine (table in hard rule 1); on ELK, re-read "How ELK actually places things" in
  UNTANGLING.md — you're probably fighting a known behavior.
- Apply a topology fix: bus node, border-attach, reorder endpoints, or the layered-package
  recipe — not another size tweak.
- Or **split into two diagrams** (one concern each). An overview that needs both a forward
  flow and an invalidation flow, or callers *and* deep internals, is usually two diagrams
  wearing one trench coat — splitting is faster and reads better than forcing one clean.
- If it still won't cooperate and the right shape is genuinely ambiguous, ask the user rather
  than burning more render cycles.
