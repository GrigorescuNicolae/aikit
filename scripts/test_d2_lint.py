"""Synthetic d2-shaped SVG fixtures for the diagrams plugin's d2-lint geometry checks."""
import base64
import importlib.util
import unittest
from pathlib import Path

LINT = Path(__file__).resolve().parent.parent / 'plugins/diagrams/bin/d2-lint.py'
spec = importlib.util.spec_from_file_location('d2_lint', LINT)
d2_lint = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d2_lint)


def group(d2_id, body):
    cls = base64.b64encode(d2_id.replace('>', '&gt;').encode()).decode()
    return f'<g class="{cls}">{body}</g>'


def box(d2_id, x, y, w=100, h=60, label=None, label_y=None, icon=None):
    text = f'<text x="{x + w / 2}" y="{label_y or y + h / 2}" style="text-anchor:middle;font-size:16px">{label or d2_id}</text>'
    image = f'<image href="data:x" x="{icon[0]}" y="{icon[1]}" width="{icon[2]}" height="{icon[2]}"/>' if icon else ''
    return group(d2_id, f'<g class="shape"><rect x="{x}" y="{y}" width="{w}" height="{h}"/></g>{text}{image}')


def edge(src, dst, d):
    return group(f'({src} -> {dst})[0]', f'<path d="{d}" class="connection stroke-B1"/>')


def svg(*parts):
    return '<svg>' + ''.join(parts) + '</svg>'


class D2LintTests(unittest.TestCase):
    def test_clean_diagram_has_no_findings(self):
        self.assertEqual(d2_lint.lint(svg(box('a', 0, 0), box('b', 0, 200), edge('a', 'b', 'M 50 60 L 50 200'))), [])

    def test_edge_through_unrelated_shape(self):
        found = d2_lint.lint(svg(box('a', 0, 0), box('mid', 0, 100), box('b', 0, 200), edge('a', 'b', 'M 50 60 L 50 200')))
        self.assertIn("edge '(a -> b)[0]' runs through shape 'mid'", found)

    def test_edge_inside_its_own_container_is_fine(self):
        found = d2_lint.lint(svg(box('grp', -20, -20, 140, 300), box('grp.a', 0, 0), box('grp.b', 0, 200),
                                 group('grp.(a -> b)[0]', '<path d="M 50 60 L 50 200" class="connection"/>')))
        self.assertEqual([f for f in found if 'runs through' in f], [])

    def test_edge_cuts_a_label_placed_outside_its_shape(self):
        found = d2_lint.lint(svg(box('a', 0, 0, label='API gateway', label_y=80), box('b', 0, 200),
                                 edge('a', 'b', 'M 50 60 L 50 200')))
        self.assertIn('edge \'(a -> b)[0]\' cuts the label of \'a\' ("API gateway")', found)

    def test_icon_over_label(self):
        found = d2_lint.lint(svg(box('a', 0, 0, label='Gate', icon=(40, 20, 24))))
        self.assertIn('icon overlaps the label of \'a\' ("Gate")', found)

    def test_container_icon_over_its_child(self):
        found = d2_lint.lint(svg(box('grp', 0, 0, 200, 200, label='Group', label_y=-10, icon=(80, 10, 40)),
                                 box('grp.a', 50, 40)))
        self.assertIn("icon of 'grp' touches shape 'grp.a' (< 8px apart)", found)

    def test_crossing_edges(self):
        found = d2_lint.lint(svg(box('a', 0, 0), box('b', 300, 0), box('c', 0, 300), box('d', 300, 300),
                                 edge('a', 'd', 'M 100 60 L 300 300'), edge('b', 'c', 'M 300 60 L 100 300')))
        self.assertIn("edges '(a -> d)[0]' and '(b -> c)[0]' cross", found)

    def test_markdown_block_is_a_shape_without_label(self):
        title = group('title', '<g class="shape"></g><svg x="0" y="100" width="300" height="40">'
                               '<text x="0" y="31" font-size="32">Title</text></svg>')
        found = d2_lint.lint(svg(title, box('a', 100, 0), box('b', 100, 200), edge('a', 'b', 'M 150 60 L 150 200')))
        self.assertIn("edge '(a -> b)[0]' runs through shape 'title'", found)

    def test_strip_only_flagged_with_enough_shapes(self):
        row = [box(f'n{i}', i * 200, 0) for i in range(6)]
        self.assertTrue(any('strip' in f for f in d2_lint.lint(svg(*row))))
        self.assertFalse(any('strip' in f for f in d2_lint.lint(svg(*row[:3]))))


if __name__ == '__main__':
    unittest.main()
