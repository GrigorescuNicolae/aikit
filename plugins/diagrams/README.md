# diagrams

Two interchangeable diagram skills that share one house style (`CONVENTIONS.md`): short
node labels, one concern per diagram, a semantic color palette, and visual verification
of every render.

| Skill | Use it when | Needs |
|-------|-------------|-------|
| `/mermaid` | The diagram lives in Markdown: README, PR, issue, wiki, docs. Renders in place on GitHub, GitLab, Obsidian, Azure DevOps Wiki, VS Code. | `mmdc` (`npm i -g @mermaid-js/mermaid-cli`) or `npx` |
| `/d2` | You need a polished standalone PNG/SVG: dense layouts, brand icons, pixel-uniform peers. | `d2` CLI (`pacman -S d2`, or the installer at d2lang.com), network for icons |

Both are typed only (`disable-model-invocation: true`). Pick by **surface**: Markdown-native
means Mermaid, a standalone image means d2.

## Verifying large diagrams

A big render looks clean as a thumbnail even when edges cross through boxes. The bundled
helper slices a PNG into native-resolution tiles so Claude can read every region:

```
python3 bin/crop-verify.py diagram.png      # tiles land in verify-tiles/
```

It uses Pillow if installed, otherwise ImageMagick.

## Install

```
/plugin install diagrams@aikit
```
