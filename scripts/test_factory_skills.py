"""Static contracts for factory's explicit public commands (no live operations)."""
import ast
import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
FACTORY = ROOT / "plugins" / "factory"
COMMANDS = ("plan", "investigate", "build", "review", "qa", "publish")


def skill(name):
    return (FACTORY / "skills" / name / "SKILL.md").read_text()


class FactorySkillContracts(unittest.TestCase):
    def test_public_commands_are_explicit_only(self):
        expected = {"factory", *(f"factory-{name}" for name in COMMANDS)}
        actual = {p.parent.name for p in (FACTORY / "skills").glob("*/SKILL.md")}
        self.assertEqual(expected, actual, "Worker roles must be references, not extra skills")
        for name in sorted(expected):
            with self.subTest(command=name):
                text = skill(name)
                frontmatter = text.split("---", 2)[1]
                self.assertRegex(frontmatter, rf"(?m)^name: {re.escape(name)}$")
                self.assertRegex(frontmatter, r"(?m)^disable-model-invocation: true$")
                self.assertRegex(frontmatter, r"(?m)^description: .+")
                for part in ("result", "evidence", "blockers", "ONE recommended next action"):
                    self.assertIn(part, " ".join(text.split()))
                self.assertIn("not authorization", text)

    def test_no_public_worker_names_in_model_invocation_allowlist(self):
        tree = ast.parse((ROOT / "scripts" / "lint-skills.py").read_text())
        assignment = next(n for n in tree.body if isinstance(n, ast.Assign)
                          and any(isinstance(t, ast.Name) and t.id == "MODEL_INVOCABLE"
                                  for t in n.targets))
        names = ast.literal_eval(assignment.value)
        self.assertTrue(names.isdisjoint({"factory", *(f"factory-{n}" for n in COMMANDS)}))

    def test_selector_only_recommends_and_explicit_stop(self):
        text = skill("factory")
        for name in COMMANDS:
            self.assertIn(f"`/factory-{name}`", text)
        for contract in ("read-only selector", "never invoke", "sole mutation exception",
                         "Do not claim", "Completed `done` is terminal", "Legacy v1"):
            self.assertIn(contract, text)
        self.assertNotIn("then humanizer", text)

    def test_build_requires_independent_review_and_acceptance(self):
        text = skill("factory-build")
        for contract in ("separate Builder Agent", "separate independent reviewer",
                         "engineering:ponytail-review", "actual CLI baseline runner",
                         "manual/browser/live", "pending", "at most two remediation rounds",
                         "incomplete, unreviewed implementation", "never invoke it",
                         "reviewerId must differ from preparerId", "QA is optional"):
            self.assertIn(contract, text)

    def test_qa_is_optional_scoped_and_reviewed(self):
        text = skill("factory-qa")
        for contract in ("QA is optional and standalone", "do not require a full Plan",
                         "editPaths", "behavior-preservation", "human gate",
                         "new dependencies", "actual CLI baseline runner",
                         "separate independent review", "engineering:tdd",
                         "At most two", "never launch"):
            self.assertIn(contract, text)

    def test_standalone_review_is_read_only_and_authority_bounded(self):
        text = skill("factory-review")
        for contract in ("exact target", "base/merge-base", "technical-only review",
                         "never certify functional acceptance", "Strictly read-only",
                         "no code/test fixes", "claim/begin/conclude/advance",
                         "not a shortcut to publication", "not authorization"):
            self.assertIn(contract, text)

    def test_plan_investigate_publish_do_not_chain(self):
        plan = skill("factory-plan")
        for contract in ("spec AND technical", "executionDigest", "criteria",
                         "argv", "do not launch it", "No product/test implementation"):
            self.assertIn(contract, plan)
        investigate = skill("factory-investigate")
        for contract in ("precise question", "engineering:diagnosing-bugs",
                         "only after explicit consent", "No production fix",
                         "Never invoke that recommendation"):
            self.assertIn(contract, investigate)
        publish = skill("factory-publish")
        for contract in ("explicit user invocation", "begin command publish",
                         "productivity:humanizer", "existing guarded CLI publish",
                         "githubIssueLink:true", "provider-generated", "no second advance",
                         "QA is optional", "pending manual/browser evidence"):
            self.assertIn(contract, publish)

    def test_workers_are_references_with_no_nested_agents(self):
        for role in ("builder", "test-improver", "reviewer"):
            with self.subTest(role=role):
                text = (FACTORY / "references" / f"{role}-role.md").read_text()
                self.assertIn("not a command", text)
                self.assertRegex(text.lower(), r"no nested (agents|reviewers)")
        reviewer = (FACTORY / "references" / "reviewer-role.md").read_text()
        for field in ("review:independent", "executionDigest", "reviewerId", "coverage",
                      "spec", "correctness", "tests", "authority", "insufficient_data"):
            self.assertIn(field, reviewer)

    def test_legacy_and_worktree_contracts_preserved(self):
        common = (FACTORY / "references" / "command-contract.md").read_text()
        config = (FACTORY / "skills" / "factory" / "references" / "config.md").read_text()
        for contract in ("Legacy v1 is read-only", "explicit adoption", "done", "reapproval"):
            self.assertIn(contract, common)
        for contract in ("currentWorktree", "worktreeMode:reused|created", "never auto-delete",
                         "recover", "expectedOwner", "confirmedAbandoned", "adopt"):
            self.assertIn(contract, config)

    def test_versions_and_catalogues(self):
        manifest = json.loads((FACTORY / ".claude-plugin" / "plugin.json").read_text())
        marketplace = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text())
        entry = next(p for p in marketplace["plugins"] if p["name"] == "factory")
        self.assertEqual(manifest["version"], entry["version"])
        for catalogue in (ROOT / "README.md", FACTORY / "README.md",
                          ROOT / "plugins" / "productivity" / "skills" / "ask" / "SKILL.md"):
            with self.subTest(catalogue=catalogue):
                text = catalogue.read_text()
                for name in COMMANDS:
                    self.assertIn(f"`/factory-{name}`", text)
                self.assertNotIn("*(automatic, run by the pipeline)*", text)


if __name__ == "__main__":
    unittest.main()
