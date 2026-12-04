#!/usr/bin/env python3
"""Geometry lint for a D2-rendered SVG (d2 v0.10+): reports edges through shapes or labels,
icon/label overlap, edge crossings and a strip-shaped canvas. Exit 1 when anything is found.

Usage: python3 d2-lint.py diagram.svg
"""
import base64
import html
import re
import sys
from itertools import combinations

FONT_WIDTH = 0.6   # average glyph width as a fraction of font-size (estimate, not a font metric)
MAX_RATIO = 3.0
MIN_SHAPES_FOR_RATIO = 6   # a short chain is a strip by nature
CLEARANCE = 8      # min px between an icon and any other shape; 5px already reads as touching
INSET = 2         # px shaved off a box so touching its border is not a hit


def path_points(d):
    """Absolute M/L/C/S/Q/H/V path data (what d2 emits) as a list of (x, y) vertices."""
    points, x, y = [], 0.0, 0.0
    for cmd, args in re.findall(r"([MLCSQHVZ])([^MLCSQHVZ]*)", d):
        nums = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", args)]
        if cmd == "H":
            x = nums[-1]
        elif cmd == "V":
            y = nums[-1]
        elif cmd != "Z":
            for i in range(0, len(nums) - 1, 2):
                points.append((nums[i], nums[i + 1]))
            x, y = points[-1]
            continue
        points.append((x, y))
    return points


def bbox(points, inset=0):
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return (min(xs) + inset, min(ys) + inset, max(xs) - inset, max(ys) - inset)


def text_box(attrs, body):
    x, y = float(re.search(r'\bx="([-\d.]+)"', attrs)[1]), float(re.search(r'\by="([-\d.]+)"', attrs)[1])
    size = float(re.search(r"font-size:([\d.]+)px", attrs)[1])
    lines = [html.unescape(re.sub(r"<[^>]+>", "", t)) for t in re.findall(r"<tspan[^>]*>(.*?)</tspan>", body)] or [html.unescape(body)]
    w, h = max(map(len, lines)) * size * FONT_WIDTH, len(lines) * size * 1.2
    left = {"middle": x - w / 2, "end": x - w}.get(re.search(r"text-anchor:(\w+)", attrs)[1] if "text-anchor" in attrs else "", x)
    return (left, y - size, left + w, y - size + h), " ".join(lines)


def overlaps(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def hits(seg, box, step=2.0):
    (x1, y1), (x2, y2) = seg
    n = max(1, int(max(abs(x2 - x1), abs(y2 - y1)) / step))
    return any(box[0] < x1 + (x2 - x1) * i / n < box[2] and box[1] < y1 + (y2 - y1) * i / n < box[3] for i in range(n + 1))


def crosses(s, t):
    def orient(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    if set(s) & set(t):
        return False
    return orient(*s, t[0]) * orient(*s, t[1]) < 0 and orient(*t, s[0]) * orient(*t, s[1]) < 0


def d2_id(cls):
    """d2 names each object's <g> by its base64 id; other classes ("shape") don't decode."""
    try:
        return html.unescape(base64.b64decode(cls, validate=True).decode())
    except ValueError:
        return None


def parse(svg):
    shapes, edges = {}, []
    starts = [(m.start(), d2_id(m[1])) for m in re.finditer(r'<g class="([A-Za-z0-9+/]+=*)">', svg)]
    starts = [s for s in starts if s[1]]
    for (pos, name), (end, _) in zip(starts, starts[1:] + [(len(svg), "")]):
        chunk = svg[pos:end]
        edge = re.fullmatch(r"(?:(.*)\.)?\((.+?) (?:->|<-|<->|--) (.+?)\)\[\d+\]", name)
        if edge:
            prefix = edge[1] + "." if edge[1] else ""
            d = re.search(r'<path d="([^"]+)"[^>]*class="connection', chunk)
            if d:
                edges.append((name, prefix + edge[2], prefix + edge[3], path_points(d[1])))
            continue
        shape = re.search(r'<g class="shape">(.*?)</g>', chunk, re.S)
        if not shape:
            continue
        geo = shape[1]
        markdown = re.match(r'\s*<svg x="([-\d.]+)" y="([-\d.]+)" width="([\d.]+)" height="([\d.]+)"', chunk[shape.end():])
        if not geo.strip() and markdown:  # |md| blocks (title, legend) draw their text in a nested <svg>
            x, y, w, h = map(float, markdown.groups())
            shapes[name] = {"box": (x, y, x + w, y + h), "label": None, "icon": None}
            continue
        rect = re.search(r'<rect x="([-\d.]+)" y="([-\d.]+)" width="([\d.]+)" height="([\d.]+)"', geo)
        ellipse = re.search(r"<ellipse ([^>]*)>", geo)
        if rect:
            x, y, w, h = map(float, rect.groups())
            box = (x, y, x + w, y + h)
        elif ellipse:
            cx, cy, rx, ry = (float(re.search(rf'\b{k}="([-\d.]+)"', ellipse[1])[1]) for k in ("cx", "cy", "rx", "ry"))
            box = (cx - rx, cy - ry, cx + rx, cy + ry)
        else:
            box = bbox([p for d in re.findall(r'<path d="([^"]+)"', geo) for p in path_points(d)])
        label = re.search(r"<text ([^>]*)>(.*?)</text>", chunk[shape.end():], re.S)
        icon = re.search(r'<image [^>]*x="([-\d.]+)" y="([-\d.]+)" width="([\d.]+)" height="([\d.]+)"', chunk)
        shapes[name] = {
            "box": box,
            "label": text_box(*label.groups()) if label else None,
            "icon": (lambda x, y, w, h: (x, y, x + w, y + h))(*map(float, icon.groups())) if icon else None,
        }
    return shapes, edges


def lint(svg):
    shapes, edges = parse(svg)
    findings = []
    for name, s in shapes.items():
        if s["icon"] and s["label"] and overlaps(s["icon"], s["label"][0]):
            findings.append(f"icon overlaps the label of '{name}' (\"{s['label'][1]}\")")
        for other, o in shapes.items():
            if s["icon"] and other != name and not name.startswith(other + "."):
                x0, y0, x1, y1 = s["icon"]
                if overlaps((x0 - CLEARANCE, y0 - CLEARANCE, x1 + CLEARANCE, y1 + CLEARANCE), o["box"]):
                    findings.append(f"icon of '{name}' touches shape '{other}' (< {CLEARANCE}px apart)")
    for name, src, dst, pts in edges:
        segs = list(zip(pts, pts[1:]))
        for other, s in shapes.items():
            related = other in (src, dst) or src.startswith(other + ".") or dst.startswith(other + ".")
            inner = (s["box"][0] + INSET, s["box"][1] + INSET, s["box"][2] - INSET, s["box"][3] - INSET)
            if not related and any(hits(g, inner) for g in segs):
                findings.append(f"edge '{name}' runs through shape '{other}'")
            if s["label"] and any(hits(g, s["label"][0]) for g in segs):
                findings.append(f"edge '{name}' cuts the label of '{other}' (\"{s['label'][1]}\")")
    for (a, *_, pa), (b, *_, pb) in combinations(edges, 2):
        if any(crosses(s, t) for s in zip(pa, pa[1:]) for t in zip(pb, pb[1:])):
            findings.append(f"edges '{a}' and '{b}' cross")
    if len(shapes) >= MIN_SHAPES_FOR_RATIO:
        x0, y0, x1, y1 = bbox([c for s in shapes.values() for c in (s["box"][:2], s["box"][2:])])
        ratio = max(x1 - x0, y1 - y0) / max(1.0, min(x1 - x0, y1 - y0))
        if ratio > MAX_RATIO:
            findings.append(f"canvas is a {ratio:.1f}:1 strip (max {MAX_RATIO:.0f}:1)")
    return findings


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    found = lint(open(sys.argv[1], encoding="utf-8").read())
    print("\n".join(found) or "clean")
    sys.exit(1 if found else 0)
