"""Regression tests against disposable Git histories and generated files."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        self.git("init", "-q", "-b", "main")
        self.git("config", "user.name", "YADL Test")
        self.git("config", "user.email", "yadl@example.invalid")
        self.git("config", "commit.gpgsign", "false")

    def git(self, *args):
        return subprocess.check_output(["git", *args], cwd=self.repo, text=True).strip()

    def commit(self):
        self.git("add", ".")
        self.git("commit", "-qm", "fixture")
        return self.git("rev-parse", "HEAD")

    def check_version(self, base, expected):
        result = subprocess.run([sys.executable, ROOT / "scripts/check_version.py", base],
                                cwd=self.repo, text=True, capture_output=True)
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        if expected:
            self.assertIn("Bump plugin.json", result.stderr)

    def test_version_changes(self):
        manifest = self.repo / "plugin.json"
        manifest.write_text('{"version":"1.0.1"}')
        (self.repo / "skills").mkdir()
        file = self.repo / "skills/overview.md"
        file.write_text("test")
        base = self.commit()
        (self.repo / "README.md").write_text("doc")
        self.commit()
        self.check_version(base, 0)
        file.rename(self.repo / "overview.md")
        base2 = self.commit()
        self.check_version(base, 1)
        (self.repo / "skills/résumé.md").write_text("unicode")
        base3 = self.commit()
        self.check_version(base2, 1)
        self.git("switch", "-qc", "work")
        (self.repo / "agents").mkdir()
        (self.repo / "agents/verifier.md").write_text("# change")
        self.commit()
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "test merge", "work")
        self.check_version(base3, 1)
        manifest.write_text('{"version":"1.1.0"}')
        self.commit()
        self.check_version(base, 0)

    def test_sync_restores_templates_and_is_idempotent(self):
        for folder in ("agents", "scripts", "skills", ".claude-plugin", ".cursor-plugin"):
            shutil.copytree(ROOT / folder, self.repo / folder, ignore=shutil.ignore_patterns("__pycache__"))
        for name in ("package.json", "plugin.json"):
            shutil.copy(ROOT / name, self.repo)
        resources = self.repo / "skills/init-repo/resources"
        changed = [resources / "spec.template.md", resources / "plan.template.json",
                   resources / "claude-verifier.template.md"]
        for path in changed:
            path.write_text("stale")
        sync = [sys.executable, "scripts/sync.py"]
        result = subprocess.run([*sync, "--check"], cwd=self.repo, text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        for path in changed:
            self.assertIn(path.name, result.stderr)
        subprocess.run(sync, cwd=self.repo, check=True)
        subprocess.run([*sync, "--check"], cwd=self.repo, check=True)
        for path in changed:
            self.assertEqual(path.read_bytes(), (ROOT / path.relative_to(self.repo)).read_bytes())
        self.git("add", ".")
        subprocess.run(sync, cwd=self.repo, check=True)
        self.assertEqual(self.git("diff", "--name-only"), "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
