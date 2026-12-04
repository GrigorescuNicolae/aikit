# diagrams

Three diagram skills. `/d2` and `/mermaid` share one house style (`CONVENTIONS.md`): short
node labels, one concern per diagram, a semantic color palette, and visual verification
of every render. `/diagram-design` brings its own editorial design system.

| Skill | Use it when | Needs |
|-------|-------------|-------|
| `/diagram-design` | You want a refined, editorial diagram: 54 types (architecture to Sankey), hand-placed SVG, geometry checks, light/dark/full variants, imports from Mermaid, draw.io, Excalidraw, PlantUML. Output is a self-contained HTML file. | Python 3; Playwright for PNG/PDF export (or screenshot the HTML in a browser) |
| `/mermaid` | The diagram lives in Markdown: README, PR, issue, wiki, docs. Renders in place on GitHub, GitLab, Obsidian, Azure DevOps Wiki, VS Code. | `mmdc` (`npm i -g @mermaid-js/mermaid-cli`) or `npx` |
| `/d2` | You need a polished standalone PNG/SVG: dense layouts, brand icons, pixel-uniform peers. | `d2` CLI v0.10+ (`winget install Terrastruct.D2`, `pacman -S d2`, or the installer at d2lang.com), network for icons |

All three are typed only (`disable-model-invocation: true`). Pick by **surface**: Markdown-native
means Mermaid, a standalone image means d2, a presentation-grade page means diagram-design.

## Verifying large diagrams

A big render looks clean as a thumbnail even when edges cross through boxes. The bundled
helper slices a PNG into native-resolution tiles so Claude can read every region:

```
python3 bin/crop-verify.py diagram.png      # tiles land in verify-tiles/
```

It uses Pillow if installed, otherwise ImageMagick.

## Geometry lint (d2)

`bin/d2-lint.py` reads a d2 v0.10+ SVG and reports edges through shapes, edges cutting a
label, icon/label overlap, edge crossings and a > 3:1 strip, naming each object by its d2 id.
Exit code 1 when it finds something.

```
python3 bin/d2-lint.py diagram.svg
```

## Install

```
/plugin install diagrams@aikit
```
