# Untangling edges

Read this when the rendered PNG shows a defect: an edge crossing, an edge routed
through a node body, a dented border, or a many-to-many bundle. Not needed on a
clean first render.

These recipes were verified on **ELK**. On TALA, try the topology fixes (bus node,
border-attach, reorder) first; if the layout still fights you, switch the file to ELK.

---


ELK routes each edge independently and **will not** untangle a bad topology for you. When
the PNG looks messy in the middle, fix the *topology*, not the layout.

### How ELK actually places things (read this before nudging sizes)

These behaviors are verified and counter-intuitive — knowing them up front saves a long
guess-and-render loop:

- **`direction` does NOT reliably stack chained containers.** `A -> B -> C` between three big
  grid containers often lays out *horizontally* (A left, C right) even under `direction: down`.
  Don't fight it by tweaking direction — design for the placement ELK gives you (callers on
  one side, target on the other) and route accordingly.
- **An edge from a grid cell to an outside node routes through the sibling cells.** In a
  `grid-rows: 1` row, `a1 -> X` runs straight through `a2`/`a3`. Use a column so edges exit
  sideways, draw from the container, or reorder (see "Edges that route through node bodies").
- **An edge to a node deep inside a container climbs through the layers above it.** Attach to
  the **container border** instead and name the target in the label.
- **Declaration order = visual order inside a grid.** Put a node nearest whatever links to it.
- **Grid layout is per-container; the rest stays ELK.** A `grid-rows`/`grid-columns` container
  lays its own children on a grid while top-level nodes still route via ELK.
- When the layout simply won't cooperate, that's a signal to change the topology or split —
  see "When to stop nudging" at the end.

### Many-to-many between two containers

Several nodes on the left each connecting to several on the right (e.g. two services → four
shared Redis keys) weave into an unreadable bundle.

- **Collapse the fan-out with a bus/junction node.** Don't draw N×M long-haul edges. Route
  every source into **one** small junction (`shape: diamond`, ~24×24) and draw a single clean
  edge from it into the container. 2 sources × 4 targets drops from 8 crossing lines to 2.
  (This same bus node is the fix for rule "dented borders" below.)
- **Order endpoints to match.** List the target nodes top→bottom in the same order the edges
  leave the sources, so lines run parallel instead of crossing.
- **Separate forward from back-channel.** Don't let forward edges (`read/write`) and return
  edges (`notify / evict / invalidate`) share one horizontal corridor — give the back-channel
  its own vertical lane, or split it into a second diagram (one "happy-path" flow, one
  "invalidation/backplane" flow). Two overlaid flows in one picture is the usual cause of an
  unreadable middle.
- **Anchor every label to its edge.** A label belongs *on* the edge (`a -> b: "L2 r/w"`),
  never floating in the gap — a detached mid-air label reads as "not aligned". Keep it 2–3
  words; move any sentence-length note to a legend block.

### Many edges into one side dent the target's border

When several edges enter the same side of a node, ELK assigns them ports along that edge; if
the node is **narrower than the span of incoming edges**, a port lands on/near a corner and
ELK routes the final segment *along the border* — the box renders with a notch/step bitten
out of it (verified). Fix:

- **Widen the target** so all incoming ports sit comfortably *inside* the edge, away from the
  corners. Often enough on its own.
- **Or collapse to a bus node** (above): one junction, one clean edge into the target.
  Verified to keep the border intact, and it removes the fan-in crossings too.
- Treat any dented/stepped node outline in the PNG as this defect — never ship it.

### Edges that route straight through node bodies

The ugliest defect: a line crossing *through* a box (not around it). Three verified causes,
each with a topology fix — widening/moving won't help:

- **A grid cell's edge crosses its siblings.** An edge from one child of a `grid-rows`/
  `grid-columns` container to a node *outside* the container routes through the cells between
  it and the exit (verified: in a `grid-rows: 1` row, `a1 -> X` runs straight through `a2`
  and `a3`). Fixes: put the children in a column (`grid-columns: 1`) so edges exit sideways
  into open space, **or** reorder so the connected child sits nearest the exit, **or** draw
  one edge from the *container* instead of from each child.
- **A long edge to a deep layer climbs through the layers above it.** An external caller
  pointing at a specific box deep inside a tall container (e.g. `client -> pkg.barrel` when
  `barrel` is the 3rd of 7 stacked layers) makes ELK route the edge up/through the other
  layer boxes. Fix: **attach the edge to the container border, not the inner node** —
  `client -> pkg: "POST /v1 -> api"` — and name the target layer in the label. The arrow
  lands on the border and never crosses an inner box.
- **A skip-edge passes through the node it skips.** `core -> shared` drawn alongside
  `core -> modules -> shared` runs straight down through `modules`. Drop the redundant
  skip-edge (the path is implied) or route the chain so the skip has clear space.

### Reorder endpoints to keep cross-edges short

A `source -> target` where the target sits at the far end of a column makes the edge travel
the whole column (often through it). Put the target *nearest* its source — e.g. if an
`LLM agent` links to `mcp-server` inside an apps stack, make `mcp-server` the **first** child
so the edge is short. Declaration order in a grid = visual order.

### Recipe: external callers → a layered package

The classic "clients + a layered internal package" overview tangles every time if you point
each caller at a deep inner layer. This shape renders clean (verified — it's what survived a
long iterate loop):

- **One `callers` block on one side, stacked vertically** (`grid-columns: 1` wrapping the
  caller groups) so every caller is flush against the gap and its edge exits into open space —
  nothing sits *between* a caller and the package.
- **The package is a vertical layer stack** on the other side.
- **External edges attach to the package border, not inner layers** — put the target layer in
  the label. A few short edges beat many long ones.

```
callers: "" {
  grid-columns: 1
  style: { fill: transparent; stroke: transparent }
  consumers: { grid-columns: 1; http; npm; llm }
  apps:      { grid-columns: 1; mcp; web; sdk }   # mcp first: it's what `llm` links to
}
pkg: "payroll-engine package" {
  grid-columns: 1
  api; integration; barrel; library; core; shared
  api -> integration -> barrel -> library -> core -> shared
}
callers.apps             -> pkg: "HTTP -> api"      # one edge for the whole group
callers.consumers.http   -> pkg: "POST /v1 -> api"
callers.consumers.npm    -> pkg: "import -> barrel"
callers.consumers.llm    -> callers.apps.mcp: "MCP"
```

