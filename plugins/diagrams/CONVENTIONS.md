# Diagram conventions — shared by `/d2` and `/mermaid`

House rules that apply whichever tool renders the diagram.

---

## Text economy — a node is a name, not documentation

**The implementation detail belongs in the prose/ticket/doc next to the diagram, not inside
the box.**

- **Label = short intent phrase (≈2–5 words).** Name *what happens*, not *how*.
  `invalidate cache (both apps)` — not
  `FusionCacheProvider: Remove(wcf:appsettings:{tenant}:{key}) + RemoveByTag(appsettings:{tenant})`.
- **One idea per node.** A label listing `Remove(...) + RemoveByTag(...)` is two operations
  fighting in one box — collapse to the single intent, or split into two nodes only if the
  *flow* genuinely branches.
- **Strip qualifiers that aren't load-bearing.** Drop namespaces, file names
  (`MainWindow.xaml.cs`), build conditions (`non-DEBUG builds only`), and method
  receivers — they're reference material, not flow. If a condition truly gates the path,
  put it on the *edge* (`flag = true`), not in the node.
- **Identifier/key formats go to a legend, never a node body.** `__fc:appsettings:{tenant}`,
  cache-key shapes, DB index numbers → a single `legend: |md … |` block or the surrounding
  doc. The node just says `tag cache tenant`.
- **Sticky-note blocks are a smell.** A paragraph-sized note pinned next to the diagram
  ("Either path alone invalidates BOTH apps…") means that prose belongs in the doc,
  not the canvas. Keep at most a one-line caption.
- **Rule of thumb:** if any node needs more than ~2 lines or a reader pauses to *parse* it,
  the detail is in the wrong place. Move it out and re-render.

---

## Size budget — split before you cram

- **≤ 12–15 nodes per diagram** (d2: per board). Past that, split into an overview plus detail
  diagrams (d2: link containers to `layers`).
- **Edge labels 1–3 words** (`HTTPS`, `writes`, `yes`).
- **Aspect ratio ≤ 3:1.** A thin strip is a layout defect: merge stages along the main
  spine to ≤ 5, wrap unordered peers in a grid or subgraph, or split. Flipping the
  direction only rotates the strip.

---

## Verifying large diagrams (don't get fooled by the thumbnail)

A wide/tall diagram is **downscaled** when you view the whole PNG — and downscaling hides the
exact defects above (edges through nodes, floating labels, icon/text overlap all vanish into a
tidy-looking thumbnail). **A clean thumbnail is not verification.** If the PNG is bigger than
~1500px on a side, inspect it at native pixels:

- **Use the bundled crop helper** — no need to hand-write a cropper:
  ```
  python3 "${CLAUDE_PLUGIN_ROOT}/bin/crop-verify.py" diagram.png
  ```
  It slices the PNG at **native resolution** into a grid of overlapping ≲1500px tiles (both
  dimensions, so wide *and* tall diagrams work) next to the source (in `verify-tiles/`, named
  `…r<row>c<col>.png`), printing each path. **Read every tile.** Flags: `--out-dir <dir>`,
  `--max-tile <px>` (default 1500), `--overlap <px>`. Needs Pillow or ImageMagick. Also render the SVG for crisp zoom.
- Inspect the **junctions** specifically — where many edges meet a node or container border is
  where through-node routing and dents hide.
