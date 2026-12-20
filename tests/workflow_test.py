"""Regression checks for project setup and the contracts shared across skills."""
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import tomllib
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILLS = ROOT / "skills"
INIT = SKILLS / "init-repo"
RES = INIT / "resources"
SHIP = SKILLS / "ship/references"


def example_json(heading):
    section = (SHIP / "run-plan.md").read_text().split(heading, 1)[1].split("\n## ", 1)[0]
    return section.split("```json", 1)[1].split("```", 1)[0]


class WorkflowTest(unittest.TestCase):
    def test_reviewer_contracts(self):
        expected = (SHIP / "verifier-rubric.md").read_text()
        for path in [ROOT / "agents/claude/verifier.md", *RES.glob("*verifier*.md")]:
            self.assertEqual(path.read_text().split("\n---\n", 1)[1].strip(), expected.strip(), path)
        codex = tomllib.loads((RES / "codex-verifier.template.toml").read_text())
        self.assertEqual(codex["name"], "yadl-verifier")
        for host in ("claude", "copilot"):
            profile = next(RES.glob(f"{host}-verifier*.md"))
            self.assertIn("\nname: yadl-verifier\n", profile.read_text())
        self.assertEqual(list(RES.glob("agy-verifier*.md")), [])
        claude_fm = (RES / "claude-verifier.template.md").read_text().split("\n---\n", 1)[0]
        self.assertNotIn("subagent:", claude_fm)
        self.assertNotIn("mainAgent:", claude_fm)
        self.assertRegex(claude_fm, r"(?m)^readonly:\s*true\s*$")
        self.assertEqual(
            re.findall(r"(?m)^\s*-\s*(\S+)\s*$", claude_fm.split("\ntools:\n", 1)[1]),
            ["Read", "Grep", "Glob"],
        )
        self.assertIsInstance(codex["description"], str)
        self.assertEqual(codex["developer_instructions"], expected)
        for value in codex["features"].values():
            self.assertIsInstance(value, bool)
        self.assertIs(codex["features"]["shell_tool"], False)
        self.assertIs(codex["features"]["request_permissions_tool"], False)
        for verdict in ("PASS", "FAIL", "BLOCKED", "INCONCLUSIVE"):
            self.assertIn(verdict, expected)
        for field in ("Axis A", "Axis B", "target Bolt", "AC ID", "unchanged"):
            self.assertIn(field, expected)
        review_brief = (SHIP / "review-brief.md").read_text()
        readme = (ROOT / "README.md").read_text()
        init_skill = (INIT / "SKILL.md").read_text()
        self.assertIn("Antigravity `research`", review_brief)
        self.assertIn("Built-in `research` (sandboxed)", readme)
        self.assertIn("built-in `research` subagent", init_skill)
        for doc in (review_brief, readme):
            self.assertIn("--sandbox", doc)
            self.assertIn("grep_search", doc)
            self.assertIn("no-ops", doc)
            self.assertIn("BLOCKED", doc)
            self.assertIn("CLAUDE.md", doc)
            self.assertIn("Bash", doc)

    def test_receipt_is_bound_to_reviewed_snapshot_and_bolt(self):
        plan = json.loads(example_json("## Check approval before implementation"))
        example = example_json("## Example receipt for Bolt 1")
        receipt = json.loads(example)
        self.assertEqual(receipt["revision"], plan["revision"])
        self.assertEqual(receipt["bolt"], 1)
        self.assertEqual(set(receipt["criteria"]),
                         {ac for ac, row in plan["criteria"].items() if row["bolt"] == 1})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipt.json"
            script = SKILLS / "ship/scripts/check_receipt.py"

            def run(text, snapshot, *acs):
                path.write_text(text.replace("<reviewed head SHA>", "before-fix"))
                return subprocess.run([sys.executable, script, path, snapshot, *acs],
                                      capture_output=True, text=True)

            result = run(example, "before-fix", "AC-01")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Missing criterion AC-02", run(example, "before-fix", "AC-01", "AC-02").stderr)
            self.assertIn("Snapshot", run(example, "after-fix", "AC-01").stderr)
            row = receipt["criteria"]["AC-01"]
            self.assertNotEqual(run(example, "before-fix", "AC-01", "AC-01").returncode, 0)
            for field in ("axis_a", "axis_b", "verdict"):
                for result in ("FAIL", "BLOCKED", "INCONCLUSIVE", None):
                    bad = json.dumps({**receipt, field: result})
                    self.assertNotEqual(run(bad, "before-fix", "AC-01").returncode, 0)
            for field in receipt:
                bad = json.dumps({k: v for k, v in receipt.items() if k != field})
                self.assertNotEqual(run(bad, "before-fix", "AC-01").returncode, 0, field)
            for change in (dict(implementation="quota.ts"), dict(implementation="<path:line>"),
                           dict(evidence=""), dict(evidence="**pending**."), dict(result="FAIL"),
                           dict(extra="FAIL"), dict(evidence=None)):
                bad = json.dumps(dict(receipt, criteria={"AC-01": {**row, **change}}))
                self.assertIn("Missing evidence", run(bad, "before-fix", "AC-01").stderr)
            extra = json.dumps(dict(receipt, criteria={"AC-01": row, "AC-02": row}))
            self.assertIn("Unexpected criterion", run(extra, "before-fix", "AC-01").stderr)
            for bad in (example + "\\n- Axis B:\\n  FAIL", "```json\\n" + example + "```",
                        example + example, example.replace('"axis_b":', '"axis_b":"FAIL","axis_b":'),
                        example.replace('"result":', '"result":"FAIL","result":'),
                        example.replace('"AC-01":', '"AC-01":{},"AC-01":'),
                        example.replace('"review":', '"Axis B":"FAIL","review":'),
                        json.dumps({**receipt, "revision": float("nan")}),
                        example.replace('Spec 014', r'\ud800')):
                self.assertNotEqual(run(bad, "before-fix", "AC-01").returncode, 0)

    def test_independent_evidence_required_for_delivery(self):
        example = example_json("## Example receipt for Bolt 1")
        block = example_json("## Standalone receipt checks")
        with tempfile.TemporaryDirectory() as tmp:
            receipt = Path(tmp) / "receipt.json"
            evidence = Path(tmp) / "evidence.json"
            receipt.write_text(example.replace("<reviewed head SHA>", "current"))
            good = block.replace("<reviewed head SHA>", "current")

            def run(contents):
                evidence.write_text(contents)
                return subprocess.run([sys.executable, SKILLS / "ship/scripts/check_receipt.py",
                                       receipt, "current", "AC-01", "--evidence", evidence],
                                      capture_output=True, text=True)

            self.assertEqual(run(good).returncode, 0)
            for old, new, reason in [
                ("current", "stale", "snapshot"),
                ("[0]", "[]", "BLOCKED"), ("[0]", "[false]", "BLOCKED"),
                ("[0]", "[0, 1]", "INCONCLUSIVE"), ("[0]", "[1]", "FAIL"),
                ('"snapshot":', '"snapshot": "old", "snapshot":', "Duplicate"),
                ("AC-01", "AC-02", "AC-01"),
                ('"PASS"', '"N/A"', "invalid result"),
                ('"PASS"', '"FAIL"', "FAIL"),
                ('"N/A"', '"BLOCKED"', "BLOCKED"),
                ('"N/A"', '"INCONCLUSIVE"', "INCONCLUSIVE"),
                ("Only queues a local job", " ", "deadlines"),
                ("Only queues a local job", "pending", "deadlines"),
                ("Only queues a local job", "**pending**.", "deadlines"),
                ("assertions", "other", "assertions"),
            ]:
                with self.subTest(change=new):
                    result = run(good.replace(old, new, 1))
                    self.assertNotEqual(result.returncode, 0)
                    self.assertIn(reason, result.stderr)

    def test_approval_and_delivery_contracts(self):
        spec = (SKILLS / "spec/references/spec.template.md").read_text()
        quick = (SKILLS / "quick/SKILL.md").read_text()
        ship = (SKILLS / "ship/SKILL.md").read_text()
        delivery = (SHIP / "delivery-checklist.md").read_text()
        plan = json.loads((SKILLS / "spec/references/plan.template.json").read_text())
        self.assertIn("plan.json", spec)
        self.assertEqual(plan["revision"], 1)
        self.assertEqual(plan["status"], "Draft")
        self.assertEqual(plan["approvals"], [])
        self.assertIn("AC-01", plan["criteria"])
        self.assertIn("zero manual rollout", quick)
        self.assertIn("partial diff", quick)
        self.assertIn("compare the current revision and scope with the approval record", ship)
        self.assertIn("older revision, stop with no edits", ship)
        self.assertIn("request approval for the current revision or the approved source", ship)
        self.assertIn("-bolt-1", ship)
        self.assertIn("published branch", ship)
        self.assertIn("including affected live QA", ship)
        self.assertIn("Partial epic", delivery)
        self.assertIn("Shipped (Pending Merge)", delivery)
        self.assertIn("both", delivery)
        self.assertIn('workspace: "branch"', (SHIP / "worktree-protocol.md").read_text())
        run_plan = (SHIP / "run-plan.md").read_text()
        for doc in (ship, run_plan):
            self.assertIn("final Bolt", doc)
            self.assertIn("omit `--bolt`", doc)


if __name__ == "__main__":
    unittest.main(verbosity=2)
