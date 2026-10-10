---
name: d2
disable-model-invocation: true
description: Author D2 diagrams (flowcharts, architecture, flows) and render them to PNG + SVG with battle-tested conventions — ELK straight-line layout, Iconify icons, no icon/text overlap, a semantic color palette. Use when the user wants a diagram, flowchart, or architecture/flow visual, mentions D2/d2lang, or asks to render/diagram a process.
argument-hint: "[what to diagram] (optionally mention png | svg | both)"
allowed-tools: ["Bash(d2:*)", "Bash(python3:*)", "Read", "Write", "Edit", "Glob"]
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

1. **Check the CLI first:** run `d2 --version`. If it's missing, stop and give the install
   hint (`pacman -S d2` / `curl -fsSL https://d2lang.com/install.sh | sh -s --` / `brew install d2` / `winget install terrastruct.d2`) instead
   of failing mid-render.
2. **Clarify only if blocking:** if it's unclear *what* to diagram or *where* to save, ask.
   Otherwise default to a `diagrams/` folder next to the relevant doc, with a topic-based
   filename.
3. **One diagram = one concern.** If the subject spans several concerns (overview vs. a
   sub-procedure vs. an access path), produce multiple focused diagrams rather than one
   crammed mega-diagram — it reads better and avoids edge crossings.
4. Author the `.d2`, render PNG **and** SVG, then **verify the PNG** (see Workflow).

## Quick start

```
# straight orthogonal lines come from the ELK engine (dagre = curved)
d2 --layout elk diagram.d2 diagram.png
d2 --layout elk diagram.d2 diagram.svg
```

Save sources in a `diagrams/` folder next to the doc that links them. Put a header
comment with the render command at the top of every `.d2` file.

## Hard rules (lessons that bite if ignored)

1. **Straight lines = ELK layout.** Embed the engine in the file so re-renders stay
   consistent (the `--layout elk` CLI flag is then optional but harmless):
   ```
   vars: { d2-config: { layout-engine: elk } }
   ```
2. **ALWAYS Read the rendered PNG after generating it.** Check for icon/text overlap,
   collisions, orphaned labels, edge crossings, edges routed *through* node bodies, and dented
   borders. Never hand a diagram over unseen — re-render until clean. **Beware the thumbnail
   trap:** a large diagram is downscaled when viewed whole and looks clean even when it isn't —
   verify big diagrams at full resolution (Workflow → "Verifying large diagrams").
3. **PNG + SVG**: PNG for chat/PR/Word, SVG for zoom/markdown embed. Render both by
   default; render only PNG or only SVG if the user asked for one in `$ARGUMENTS` — but
   always render the PNG internally so you can verify it (rule 2).
4. **Icons need network at compile time** — D2 fetches the SVG from Iconify and embeds it
   into the output. If a fetch fails (offline), drop the icon rather than block the render —
   don't let a missing glyph kill the diagram.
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
icon: https://api.iconify.design/<set>/<name>.svg   # e.g. .../logos/redis.svg
```
So: look the icon up by its colon ID, then write it into the file as a slash URL.

Good Iconify sets for brands (search IDs shown in colon form):

- `logos:` — brand/product logos, e.g. `logos:microsoft-sql-server`, `logos:redis`,
  `logos:docker`, `logos:aws-s3`, `logos:microsoft-azure`, `logos:dotnet`.
- `devicon:` — dev languages/tools, e.g. `devicon:microsoftsqlserver`, `devicon:dotnetcore`.
- `skill-icons:` / dedicated Azure & AWS icon sets for cloud resources.

Use generic **`mdi:`** only for abstract nodes that have no brand — steps, decisions,
generic DB/file/report, start/stop terminals. E.g. `mdi:database-remove`, `mdi:shield-check`,
`mdi:package-variant-closed`, `mdi:file-chart`, `mdi:check-circle`, `mdi:cancel`,
`mdi:calendar-clock` → in the file as `https://api.iconify.design/mdi/shield-check.svg`.

### The icon ↔ text overlap rule (the #1 gotcha)

- In `rectangle`, `page`, `cylinder`, and container shapes, D2 stacks the icon **below**
  the label automatically → no overlap **as long as you don't force a too-small `height`**.
  Forcing `height` on an icon+multi-line-label rectangle (e.g. to make peers uniform) removes
  the room D2 would have left, and the icon overlaps the label again (verified: a 2-line label
  + brand icon needs ~`170` tall, not `110`). When you size icon boxes for uniformity, size
  them *generously*.
- In `diamond` and `oval` (and any tight shape), the icon stacks **below** the label and the
  two crowd/touch unless the shape has vertical room. **Height is the lever, not width** — a
  wide-but-short oval still crams them (verified: a `320x120` "Stage start" oval touches its
  play icon; `320x200` separates cleanly). Keep the icon **inside** and give the shape real
  height:
  ```
  gate: "Safety gate:\nbackup confirmed?" {
    shape: diamond
    icon: https://api.iconify.design/mdi/shield-check.svg
    width: 440
    height: 260
  }
  ```
  Rough sizes **when both a label and an icon are present**: diamond ~`440x260` / `380x240`,
  oval ~`340x220`, start/stop terminal oval ~`300x200` (**not** ~180 tall — that's the height
  that crams them). If a node has only a label *or* only an icon, the tight sizes are fine.
- **Do NOT use `icon.near: outside-*`** to fix overlap — it flings the icon away from the
  shape and looks orphaned. Bigger shape + inside icon is the correct fix.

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
shared axis. D2/ELK auto-sizes every box to fit its own label, so peers come out ragged and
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
  container out as a grid instead of letting ELK place children freely:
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
  tidy-stack look. (Grid is a per-container layout; the rest of the diagram still uses ELK.)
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

## Workflow

1. Pick direction + shapes from the vocabulary above; sketch nodes and edges.
2. Add the `vars` ELK block and a header comment with the render command.
3. Add icons; size up diamonds/ovals with explicit `width`/`height`.
4. **Validate before rendering** — `d2 validate diagram.d2` catches syntax errors in
   milliseconds, before you spend a multi-second render on a file that won't compile.
5. Render with `--layout elk` — PNG **and** SVG by default, or only the format requested in
   `$ARGUMENTS` (still render the PNG for verification regardless).
6. **Read the PNG at full resolution** (see below) and fix everything hard rule 2 lists —
   overlap, edge crossings, edges through node bodies, floating labels, many-to-many
   bundles, over-stuffed nodes, ragged peers, dented borders. Re-render until clean, then
   keep only the artifact(s) the user asked for.

### Verifying large diagrams

A downscaled thumbnail hides exactly the defects you are looking for. See
**Verifying large diagrams** in `${CLAUDE_PLUGIN_ROOT}/CONVENTIONS.md` for the
crop-helper invocation and what to inspect.

### When to stop nudging

Re-rendering with slightly different `width`/`height`/`grid-gap` is the slow way out of a bad
layout — it rarely fixes a *topology* problem (through-node edges, fan-in climbs, containers
ELK won't stack). **After ~3 re-renders that don't converge, stop tuning sizes and change the
structure instead:**

- Re-read "How ELK actually places things" — you're probably fighting a known behavior.
- Apply a topology fix: bus node, border-attach, reorder endpoints, or the layered-package
  recipe — not another size tweak.
- Or **split into two diagrams** (one concern each). An overview that needs both a forward
  flow and an invalidation flow, or callers *and* deep internals, is usually two diagrams
  wearing one trench coat — splitting is faster and reads better than forcing one clean.
- If it still won't cooperate and the right shape is genuinely ambiguous, ask the user rather
  than burning more render cycles.
