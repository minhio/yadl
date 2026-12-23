"""Regression checks for project setup and the contracts shared across skills."""
import json
from pathlib import Path
import re
import shutil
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


def reviewer_section(path, heading):
    """Ignore wrapping and inline emphasis while keeping unrelated sections out."""
    _, found, body = path.read_text(encoding="utf-8").partition(f"\n## {heading}\n")
    if not found:
        raise AssertionError(f"{path}: missing reviewer section {heading!r}")
    section = body.partition("\n## ")[0]
    return " ".join(section.replace("`", "").replace("*", "").split())


class WorkflowTest(unittest.TestCase):
    def test_quick_and_review_decisions_are_distinct(self):
        diagram = (ROOT / "README.md").read_text(encoding="utf-8").split("```mermaid")[1].split("```")[0]
        self.assertIn('Eligibility{"Meets every quick condition?"}', diagram)
        self.assertIn("Eligibility -- Yes --> Quick", diagram)
        self.assertIn("Eligibility -- No --> Stop", diagram)
        self.assertIn("Review -- PASS --> Team", diagram)
        self.assertRegex(diagram, r'Team\["[^"]*risk')
        self.assertIn("Team --> Triage", diagram)
        self.assertIn("Triage -- Repair within budget --> Repair", diagram)
        self.assertIn("Triage -- Clear --> Complete", diagram)
        self.assertNotIn("Three fresh", diagram)
        ship = (SHIP.parent / "SKILL.md").read_text(encoding="utf-8").split("## 5. Review")[1]
        for tier in ("Standard", "Elevated", "Thorough", "Deep"):
            self.assertIn(tier, ship)

    def test_shipping_preflight_distinguishes_installation_and_verification(self):
        kickoff = (SHIP.parent / "SKILL.md").read_text(encoding="utf-8").split("## 2. Implement")[0]
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for text in (kickoff, readme):
            for term in ("Python 3.12", "Git", "POSIX", "read-only search", "submodule",
                         "backlog.py", "check_decision.py", "external", "native"):
                self.assertIn(term, text)
        for term in ("review_snapshot.py", "--against", "handoff.py", "--prepare", "run.json"):
            self.assertIn(term, kickoff)
        recovery = (SHIP / "recovery-protocol.md").read_text(encoding="utf-8")
        for term in ("run.json", "verify_plan.py", "check_decision.py", "before discarding staging"):
            self.assertIn(term, recovery)

    def test_verifier_observation_goes_to_triage(self):
        rubric = (SHIP / "verifier-rubric.md").read_text(encoding="utf-8")
        self.assertNotIn("FAIL — Confirmed defect or violated requirement", rubric)
        self.assertIn("false clearance", rubric)
        self.assertIn("incidental", rubric)
        self.assertIn("`review`", rubric)
        feedback = (SHIP / "feedback.md").read_text(encoding="utf-8")
        self.assertIn("verifier observation", feedback)
        self.assertIn("after discovery", feedback)
        self.assertIn("`feedback`", feedback)

    def test_standalone_knowledge_guide(self):
        guide = (SHIP / "knowledge.md").read_bytes()
        for skill in ("init-repo", "quick", "spec", "ship", "review"):
            entry = SKILLS / skill
            self.assertEqual((entry / "references/knowledge.md").read_bytes(), guide)
            self.assertIn("./references/knowledge.md", (entry / "SKILL.md").read_text())
        self.assertIn(".agents/knowledge/INDEX.md", (SHIP / "verifier-rubric.md").read_text())
        self.assertIn("./knowledge.md", (SHIP / "reader.md").read_text())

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

        brief = reviewer_section(SHIP / "review-brief.md", "Choose a reviewer")
        readme = reviewer_section(ROOT / "README.md", "Reviewer permissions")
        init = reviewer_section(INIT / "SKILL.md", "4. Set up independent review in either mode")

        # The search limitation was observed in one CLI version. A custom
        # verifier still qualifies if it can search without a shell.
        for name, doc in (("review brief", brief), ("README", readme), ("init-repo", init)):
            with self.subTest(document=name, host="Antigravity"):
                self.assertRegex(doc, r"Antigravity CLI 1\.6\.1 runtime checks[^.]*deprecated no-ops")
                self.assertRegex(doc, r"confirm(?:s|ed|ing) effective read-only workspace access "
                                      r"and working repository search")
        self.assertIn("confirmed read-only access and working repository search", brief)
        self.assertIn("no write or shell (run_command) tools", brief)
        for name, doc in (("README", readme), ("init-repo", init)):
            with self.subTest(document=name, reviewer="custom"):
                self.assertRegex(doc, r"shell-free \(no run_command\) custom verifier with "
                                      r"confirmed read-only (?:file and repository )?search")

        # Each document expresses the sandbox requirement and failure case differently.
        self.assertIn("mandatory Terminal Sandbox / --sandbox for research", brief)
        self.assertIn("if sandboxing is disabled or effective read-only access and search "
                      "cannot be confirmed, report BLOCKED", brief)
        self.assertIn("requires Terminal Sandbox (--sandbox or Sandbox Mode) for research", readme)
        self.assertRegex(readme, r"working repository search[^.]*otherwise it stops with BLOCKED")
        self.assertIn("research subagent with Terminal Sandbox (--sandbox) enabled", init)
        self.assertIn("if Terminal Sandbox is disabled for research or read-only search access "
                      "cannot be established, review reports BLOCKED", init)

        for name, doc in (("review brief", brief), ("README", readme)):
            with self.subTest(document=name, host="Claude Explore"):
                self.assertRegex(doc, r"Claude Explore \(?(?:omits CLAUDE\.md at startup|"
                                      r"starts without CLAUDE\.md)")
                self.assertRegex(doc, r"retains Bash and MCP tools under parent (?:session )?permissions"
                                      r"[—,;: ]+(?:so )?confirm non-mutating access")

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
            observation = dict(receipt, review=receipt["review"] +
                               " Optional display waits on restart at display.py:5. Plain mode avoids it.")
            self.assertEqual(run(json.dumps(observation), "before-fix", "AC-01").returncode, 0)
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

    def test_standalone_ship_review_parity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("agents", "skills", "scripts", ".claude-plugin", ".cursor-plugin"):
                shutil.copytree(ROOT / name, root / name, ignore=shutil.ignore_patterns("__pycache__"))
            for name in ("plugin.json", "package.json"):
                shutil.copy(ROOT / name, root / name)
            def sync():
                return subprocess.run([sys.executable, "scripts/sync.py", "--check"],
                                      cwd=root, capture_output=True, text=True)
            self.assertEqual(sync().returncode, 0)
            for path in (root / "skills/review").rglob("*"):
                if not path.is_file():
                    continue
                rel = path.relative_to(root / "skills/review")
                dest = root / "skills/ship" / ("review.md" if rel.name == "SKILL.md" else rel)
                self.assertEqual(dest.read_bytes(), path.read_bytes())
                dest.write_text("drift")
                mismatch = sync()
                self.assertNotEqual(mismatch.returncode, 0)
                self.assertIn(dest.name, mismatch.stderr)
                dest.write_bytes(path.read_bytes())
            isolated = root / "standalone"
            shutil.move(root / "skills/review", isolated)
            self.assertIn("Establish what happened", (isolated / "references/lessons.md").read_text())
            self.assertIn("./references/lessons.md", (isolated / "SKILL.md").read_text())
            shutil.rmtree(isolated)
            for script in ("check_review", "review_snapshot", "check_lesson", "check_decision",
                           "backlog", "verify_plan", "knowledge_index", "handoff", "review_summary"):
                subprocess.run([sys.executable, f"skills/ship/scripts/{script}.py", "--help"],
                               cwd=root, stdout=subprocess.PIPE, check=True)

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
        self.assertIn("verified local predecessor", ship)
        self.assertIn("Thorough review", ship)
        self.assertLess(ship.index("## 4. Verify independently"), ship.index("## 5. Review"))
        self.assertLess(ship.index("## 5. Review"), ship.index("## 6. Deliver"))
        self.assertIn("three independent fresh readers", ship)
        self.assertIn("Review minimum:", spec)
        self.assertIn("Review follow-up:", spec)
        self.assertIn("Elevated", ship)
        self.assertIn("cumulative repair", ship)
        self.assertIn("backlog.py", delivery)
        for guidance in (quick, ship, delivery, spec, (SHIP / "recovery-protocol.md").read_text()):
            self.assertNotRegex(guidance, r"(?i)\bPRs?\b|pull request|published branch")
        for profile in [ROOT / "agents/claude/verifier.md", *RES.glob("*verifier*template*")]:
            self.assertNotRegex(profile.read_text(), r"(?i)before (?:any pull request|PR creation)")
        self.assertIn("including affected live QA", ship)
        self.assertIn("Partial epic", delivery)
        self.assertIn("Set `status` in `plan.json` to `Shipped`", delivery)
        self.assertNotIn("Shipped (Pending Merge)", delivery)
        self.assertNotIn("Mark Shipped only after a confirmed merge", delivery)
        self.assertIn("Publication is outside", delivery)
        self.assertIn("review decision", delivery)
        self.assertIn("Never relabel the old receipt", delivery)
        self.assertIn("both", delivery)
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("sets its status to `Shipped`", readme)
        self.assertNotIn("Shipped (Pending Merge)", readme)
        spec_001_plan = json.loads(
            (ROOT / "specs/archive/001-accuracy-fixes/plan.json").read_text(encoding="utf-8")
        )
        self.assertEqual(spec_001_plan["status"], "Shipped")
        self.assertIn('workspace: "branch"', (SHIP / "worktree-protocol.md").read_text())
        run_plan = (SHIP / "run-plan.md").read_text()
        for doc in (ship, run_plan):
            self.assertIn("final Bolt", doc)
            self.assertIn("omit `--bolt`", doc)


if __name__ == "__main__":
    unittest.main(verbosity=2)
