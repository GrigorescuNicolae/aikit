"""Offline tests for plugins/factory/lib/factory_core.py: parser, planner, pre-flight, splice."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "plugins" / "factory" / "lib"))
import factory_core as fc  # noqa: E402

AC = "## Acceptance Criteria\n- it works\n"


class BlockedBy(unittest.TestCase):
	def parse(self, body, comments=()):
		return fc.parse_blockers(body, list(comments))

	def test_none_is_free(self):
		p = self.parse("## Blocked by\n- None.\n")
		self.assertEqual((p["parseable"], p["blockers"]), (True, []))

	def test_refs(self):
		self.assertEqual(self.parse("## Blocked by\n- #3 the API\n- #7\n")["blockers"], [3, 7])

	def test_silence_is_not_none(self):
		self.assertFalse(self.parse("## Problem\nx\n")["parseable"])

	def test_empty_section(self):
		self.assertFalse(self.parse("## Blocked by\n\n## Next\n- #4\n")["parseable"])

	def test_none_but_names_an_issue(self):
		p = self.parse("## Blocked by\n- None, but see #26\n")
		self.assertFalse(p["parseable"])

	def test_last_section_wins(self):
		body = "> ## Blocked by\n## Blocked by\n- #1\n## Other\n## Blocked by\n- None.\n"
		self.assertEqual(self.parse(body)["blockers"], [])

	def test_section_stops_at_next_heading(self):
		self.assertEqual(self.parse("## Blocked by\n- None.\n## Notes\n- #9\n")["blockers"], [])

	def test_comment_overrides_body(self):
		self.assertEqual(self.parse("## Blocked by\n- None.\n", ["text\nblocked-by: 5, 6"])["blockers"], [5, 6])

	def test_newest_comment_wins(self):
		self.assertEqual(self.parse("", ["blocked-by: 5", "blocked-by: 8"])["blockers"], [8])

	def test_dash_is_human_gated(self):
		p = self.parse("## Blocked by\n- None.\n", ["blocked-by: -"])
		self.assertEqual((p["parseable"], p["human_gated"]), (True, True))

	def test_formatted_block_template_preserves_machine_blockers(self):
		path = Path(__file__).resolve().parent.parent / "plugins/factory/references/block-template.md"
		template = path.read_text().split("```markdown\n", 1)[1].split("```", 1)[0]
		self.assertIn("**Recommendation:**", template)
		self.assertIn("**Decision needed:**", template)
		self.assertIn("<details>", template)
		placeholder = '<issue numbers, comma-separated, or "-">'
		for value, blockers, gated in [("-", [], True), ("32, 91", [32, 91], False)]:
			with self.subTest(value=value):
				comment = template.replace(placeholder, value)
				self.assertEqual(comment.strip().splitlines()[-1], "blocked-by: " + value)
				p = self.parse("## Blocked by\n- None.\n", [comment])
				self.assertEqual((p["parseable"], p["blockers"], p["human_gated"]), (True, blockers, gated))

	def test_bad_comment(self):
		self.assertFalse(self.parse("", ["blocked-by: soon"])["parseable"])


class Graph(unittest.TestCase):
	def test_closed_blocker_clears(self):
		g = fc.dependency_graph([{"number": 2, "body": "## Blocked by\n- #1\n"}])
		self.assertTrue(g[2]["runnable"])

	def test_open_blocker_holds(self):
		g = fc.dependency_graph([{"number": 1, "body": "## Blocked by\n- None.\n"},
		                         {"number": 2, "body": "## Blocked by\n- #1\n"}])
		self.assertEqual((g[1]["runnable"], g[2]["runnable"], g[2]["open_blockers"]), (True, False, [1]))


def card(n, status, labels=(), **kw):
	return {"number": n, "title": f"t{n}", "status": status, "labels": list(labels), **kw}


class Plan(unittest.TestCase):
	def setUp(self):
		free = {"parseable": True, "runnable": True, "blockers": [], "why": ""}
		held = {"parseable": True, "runnable": False, "blockers": [9], "why": ""}
		bad = {"parseable": False, "runnable": False, "blockers": [], "why": "no section"}
		self.graph = {1: free, 2: held, 3: bad, 4: free, 5: free, 6: free, 7: free, 8: free, 10: free}

	def plan(self, items, **kw):
		return fc.plan_wave(items, self.graph, **kw)

	def test_downstream_first(self):
		p = self.plan([card(1, "Ready"), card(5, "QA"), card(4, "Review")])
		self.assertEqual([c["number"] for c in p["cards"]], [4, 5, 1])

	def test_ready_needs_free(self):
		p = self.plan([card(1, "Ready"), card(2, "Ready"), card(3, "Ready")])
		self.assertEqual([c["number"] for c in p["cards"]], [1])
		self.assertEqual([f["number"] for f in p["flag"]], [3])

	def test_unknown_to_graph_is_not_free(self):
		self.assertEqual(self.plan([card(99, "Ready")])["cards"], [])

	def test_qa_label_routes_to_qa(self):
		self.assertEqual(self.plan([card(1, "Ready", ["QA"])])["cards"][0]["lane"], "qa")

	def test_sweep_and_stranded(self):
		p = self.plan([card(6, "Blocked"), card(2, "Blocked"), card(7, "Building")])
		self.assertEqual([s["number"] for s in p["sweep"]], [6])
		self.assertEqual([s["number"] for s in p["stranded"]], [7])

	def test_merge_ready_is_skipped_until_merged(self):
		p = self.plan([card(8, "Review", ["merge-ready"], pr=20, pr_state="OPEN"),
		               card(10, "Review", ["merge-ready"], pr=21, pr_state="MERGED")])
		self.assertEqual(p["cards"], [])
		self.assertEqual([(m["number"], m["pr"]) for m in p["merged"]], [(10, 21)])

	def test_max_workers(self):
		self.assertEqual(len(self.plan([card(1, "Ready"), card(4, "Ready"), card(5, "Ready")], max_workers=2)["cards"]), 2)


class Preflight(unittest.TestCase):
	def run_pf(self, targets, merged=(), open_prs=(), closed=(), cards=(), files=None):
		return fc.preflight(list(targets), list(merged), list(open_prs), list(closed), list(cards), files)

	def test_proceed(self):
		r = self.run_pf([{"number": 1, "title": "Export invoices as CSV", "body": AC}])
		self.assertEqual(r["1"]["verdict"], "proceed")

	def test_done_by_merged_pr(self):
		r = self.run_pf([{"number": 1, "title": "x", "body": AC}],
		                merged=[{"number": 5, "title": "other", "body": "Fixes #1"}])
		self.assertEqual((r["1"]["verdict"], r["1"]["tag"]), ("hold", "done"))

	def test_mention_is_not_closing(self):
		r = self.run_pf([{"number": 1, "title": "x", "body": AC}],
		                merged=[{"number": 5, "title": "other", "body": "related to #1"}])
		self.assertEqual(r["1"]["verdict"], "proceed")

	def test_own_branch_is_not_a_duplicate(self):
		r = self.run_pf([{"number": 1, "title": "x", "body": AC}],
		                open_prs=[{"number": 5, "title": "x", "body": "Closes #1", "headRefName": "issue-1-x"}])
		self.assertEqual(r["1"]["verdict"], "proceed")

	def test_in_progress(self):
		r = self.run_pf([{"number": 3, "title": "Export invoices as CSV", "body": AC}],
		                cards=[{"number": 2, "title": "Export invoices as CSV", "status": "QA"}])
		self.assertEqual(r["3"]["tag"], "in-progress")

	def test_unclear(self):
		self.assertEqual(self.run_pf([{"number": 1, "title": "x", "body": "do it"}])["1"]["tag"], "unclear")

	def test_overlap_sequences_behind_pr_issue(self):
		r = self.run_pf([{"number": 4, "title": "Rename totals", "body": AC + "touch src/app/totals.py\n"}],
		                open_prs=[{"number": 9, "title": "Speed up export", "body": "Closes #2",
		                           "headRefName": "issue-2-x", "files": [{"path": "src/app/totals.py"}]}])
		self.assertEqual((r["4"]["verdict"], r["4"]["blocked_by"], r["4"]["conflict_with"]), ("sequence", [2], [9]))

	def test_peer_overlap_lower_goes_first(self):
		body = AC + "edit src/core/a.py\n"
		r = self.run_pf([{"number": 6, "title": "Alpha thing", "body": body},
		                 {"number": 5, "title": "Beta other", "body": body}])
		self.assertEqual((r["5"]["verdict"], r["6"]["verdict"], r["6"]["blocked_by"]), ("proceed", "sequence", [5]))


class Splice(unittest.TestCase):
	def test_replace(self):
		body = fc.splice(fc.skeleton(), "status", "> [!NOTE]\n> building")
		self.assertIn("<!-- fb:status -->\n> [!NOTE]\n> building\n<!-- /fb:status -->", body)
		self.assertEqual(fc.splice(body, "status", "> [!NOTE]\n> building"), body)

	def test_append_is_idempotent(self):
		once = fc.splice(fc.skeleton(), "history", "| build | done |", append=True)
		self.assertEqual(fc.splice(once, "history", "| build | done |", append=True), once)
		twice = fc.splice(once, "history", "| qa | done |", append=True)
		self.assertIn("| build | done |\n| qa | done |", twice)

	def test_missing_block_goes_in_order(self):
		body = "<!-- fb:status -->\ns\n<!-- /fb:status -->\n\n<!-- fb:risk -->\nr\n<!-- /fb:risk -->\n"
		out = fc.splice(body, "ac", "- [ ] one")
		self.assertLess(out.index("fb:status"), out.index("fb:ac"))
		self.assertLess(out.index("fb:ac"), out.index("fb:risk"))

	def test_into_empty_body(self):
		self.assertTrue(fc.splice("", "risk", "🟢 low").startswith("<!-- fb:risk -->"))

	def test_unknown_block(self):
		with self.assertRaises(ValueError):
			fc.splice("", "redcheck", "x")


if __name__ == "__main__":
	unittest.main()
