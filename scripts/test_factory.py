"""Public PR marker-splicing compatibility retained after the board removal.

Deliverable behavior is tested at the store and executable CLI seams in
 test_factory_store.py and test_factory_cli.py.
"""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "plugins/factory/lib"))
import factory_core as fc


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
		self.assertTrue(fc.splice("", "risk", "low").startswith("<!-- fb:risk -->"))

	def test_unknown_block(self):
		with self.assertRaises(ValueError):
			fc.splice("", "redcheck", "x")


if __name__ == "__main__":
	unittest.main()
