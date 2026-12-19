"""Regression checks for project setup and the contracts shared across skills."""
import json
from pathlib import Path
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


class WorkflowTest(unittest.TestCase):
    def test_hook_merge_twice(self):
        for path in sorted(RES.glob("*.json")):
            with self.subTest(template=path.name), tempfile.TemporaryDirectory() as tmp:
                target = Path(tmp).resolve() / "local settings.json"
                original = {"project": {"custom": True}, "hooks": {
                    "PreToolUse": [{"matcher": "Read", "hooks": [{"command": "inspect"}]}],
                    "beforeShellExecution": [{"command": "log"}],
                }}
                target.write_text(json.dumps(original))
                args = [sys.executable, INIT / "scripts/merge_hooks.py", target, path]
                first = subprocess.check_output(args, text=True)
                self.assertEqual(json.loads(target.read_text()), original)
                merged = json.loads(first)
                self.assertEqual(merged["project"], original["project"])
                for event, entries in original["hooks"].items():
                    self.assertEqual(merged["hooks"][event][0], entries[0])
                template = json.loads(path.read_text())
                if "hooks" in template:
                    for event, entries in template["hooks"].items():
                        self.assertEqual(merged["hooks"][event][1:], entries)
                else:
                    self.assertEqual(merged["destructive-command-guard"], template["destructive-command-guard"])
                target.write_text(first)
                self.assertEqual(subprocess.check_output(args, text=True), first)

    def test_merge_conflicts_leave_original_untouched(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp).resolve()
            path = root / "settings.json"
            link = root / "linked.json"
            link.symlink_to(path)
            for dest, original in (
                (link, "{}"), (path, '{"version":2}'), (path, '{"x":1,"x":2}'),
                (path, '{"hooks":{"beforeShellExecution":[{"command":"custom/destructive-guard.sh"}]}}'),
                (path, '{"hooks":{ /* local comment */ }}'),
            ):
                path.write_text(original)
                result = subprocess.run([sys.executable, INIT / "scripts/merge_hooks.py", dest,
                                         RES / "cursor-hooks.template.json"], capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertEqual(result.stdout, b"")
                self.assertEqual(path.read_text(), original)

    def test_existing_handler_with_duplicate_or_stale_copy(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp).resolve() / "settings.json"
            template = RES / "codex-hooks.template.json"
            for folder in (".agents", ".old"):
                data = json.loads(template.read_text())
                entries = data["hooks"]["PreToolUse"]
                entries.append(json.loads(json.dumps(entries[0]).replace(".agents", folder)))
                target.write_text(json.dumps(data))
                result = subprocess.run([sys.executable, INIT / "scripts/merge_hooks.py", target,
                                         template], capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertFalse(result.stdout)
                self.assertEqual(json.loads(target.read_text()), data)

    def test_reviewer_contracts(self):
        expected = (SHIP / "verifier-rubric.md").read_text()
        for path in [ROOT / "agents/verifier.md", *RES.glob("*verifier*.md")]:
            self.assertEqual(path.read_text().split("\n---\n", 1)[1].strip(), expected.strip(), path)
        codex = tomllib.loads((RES / "codex-verifier.template.toml").read_text())
        self.assertEqual(codex["developer_instructions"], expected)
        for verdict in ("PASS", "FAIL", "BLOCKED", "INCONCLUSIVE"):
            self.assertIn(verdict, expected)
        for field in ("Axis A", "Axis B", "target Bolt", "AC ID", "unchanged"):
            self.assertIn(field, expected)

    def test_receipt_is_bound_to_reviewed_snapshot_and_bolt(self):
        example = (ROOT / "README.md").read_text().split("## Verifier Receipt", 1)[1].split(chr(96) * 3, 1)[0]
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "receipt.md"
            script = SKILLS / "ship/scripts/check_receipt.py"

            def run(text, snapshot, *acs):
                path.write_text(text.replace("<reviewed head SHA>", "before-fix"))
                return subprocess.run([sys.executable, script, path, snapshot, *acs],
                                      capture_output=True, text=True)

            result = run(example, "before-fix", "AC-01")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("Missing criterion AC-02", run(example, "before-fix", "AC-01", "AC-02").stderr)
            self.assertIn("Snapshot", run(example, "after-fix", "AC-01").stderr)
            for verdict in ("BLOCKED", "INCONCLUSIVE", "FAIL"):
                bad = example.replace("Axis B — PASS", f"Axis B — {verdict}")
                self.assertNotEqual(run(bad, "before-fix", "AC-01").returncode, 0)
            blank = example.replace("quota.test.ts:81 repeated usage events", "")
            self.assertIn("Missing evidence", run(blank, "before-fix", "AC-01").stderr)
            extra = "| AC-02 | api.ts:12 | test.ts:15 | PASS |\n"
            self.assertIn("Unexpected criterion", run(example + extra, "before-fix", "AC-01").stderr)
            self.assertIn("Duplicate criterion", run(example + extra.replace("02", "01"),
                                                     "before-fix", "AC-01").stderr)
            headings = "**Axis A — Spec and test integrity**\n### Axis B — Caller impact and rollout"
            self.assertEqual(run(example + headings, "before-fix", "AC-01").returncode, 0)
            for conflict in ("- **Verdict** — FAIL", "  - Axis B — FAIL", "* Axis A: BLOCKED",
                             "**Axis A — FAIL**",
                             "AC-01 | api.ts:1 | test.ts:2 | FAIL"):
                with self.subTest(conflict=conflict):
                    self.assertNotEqual(run(example + conflict, "before-fix", "AC-01").returncode, 0)

    def test_independent_evidence_required_for_delivery(self):
        example = (ROOT / "README.md").read_text().split("## Verifier Receipt", 1)[1].split(chr(96) * 3, 1)[0]
        block = (SHIP / "evidence.md").read_text().split(chr(96) * 3 + "json")[1].split(chr(96) * 3)[0]
        with tempfile.TemporaryDirectory() as tmp:
            receipt = Path(tmp) / "receipt.md"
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
        self.assertIn("- **Revision:** 1", spec)
        self.assertIn("- **Approval:** pending", spec)
        self.assertIn("AC-01", spec)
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
