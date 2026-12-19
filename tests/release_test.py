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

    def copy_package(self):
        for folder in ("agents", "scripts", "skills", ".claude-plugin", ".cursor-plugin"):
            shutil.copytree(ROOT / folder, self.repo / folder, ignore=shutil.ignore_patterns("__pycache__"))
        for name in ("package.json", "plugin.json"):
            shutil.copy(ROOT / name, self.repo)

    def test_sync_restores_templates_and_is_idempotent(self):
        self.copy_package()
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

    def test_refresh_only_recognized_project_verifiers(self):
        self.copy_package()
        init = self.repo / "skills/init-repo"
        template = init / "resources/claude-verifier.template.md"
        command = [sys.executable, init / "scripts/refresh_verifier.py", "claude-code"]

        def run(*flags):
            return subprocess.check_output([*command, *flags], cwd=self.repo, text=True)

        def reminder(host="claude-code"):
            script = self.repo / "skills/ship/scripts/check_verifier.py"
            return subprocess.check_output([sys.executable, script, host], cwd=self.repo, text=True)

        folder = self.repo / ".claude/agents"
        profile = folder / "yadl-verifier.md"
        legacy = folder / "verifier.md"
        self.assertIn("missing", run("--apply"))
        self.assertEqual(reminder(), "")
        self.assertFalse(folder.exists())
        folder.mkdir(parents=True)
        previous = template.read_bytes()
        profile.write_bytes(previous)
        custom = previous.replace(b"name: yadl-verifier", b"name: verifier") + b"# local rule\n"
        legacy.write_bytes(custom)

        # Simulate the next release without relying on Git history in the installed skill.
        rubric = self.repo / "skills/ship/references/verifier-rubric.md"
        rubric.write_text(rubric.read_text() + "\nNew review instruction.\n")
        subprocess.run([sys.executable, "scripts/sync.py"], cwd=self.repo, check=True)
        self.assertIn("outdated", run())
        self.assertIn("init-repo", reminder())
        self.assertEqual(reminder("codex"), "")
        self.assertEqual(reminder("pi"), "")
        self.assertEqual(profile.read_bytes(), previous)
        self.assertIn("refreshed", run("--apply"))
        self.assertEqual(profile.read_bytes(), template.read_bytes())
        self.assertIn("current", run("--apply"))
        self.assertEqual(reminder(), "")
        self.assertIn("preserved", run("--legacy", "--apply"))
        self.assertEqual(legacy.read_bytes(), custom)

        profile.unlink()
        self.assertEqual(reminder(), "")
        original = previous.replace(b"name: yadl-verifier", b"name: verifier")
        legacy.write_bytes(original.replace(b"\n", b"\r\n"))
        self.assertIn("outdated", reminder())
        profile.write_bytes(previous)
        self.assertEqual(reminder(), "")  # Two managed profiles need manual resolution.
        profile.unlink()
        self.assertIn("refreshed", run("--legacy", "--apply"))
        self.assertEqual(reminder(), "")
        expected = template.read_bytes().replace(b"name: yadl-verifier", b"name: verifier")
        self.assertEqual(legacy.read_bytes(), expected.replace(b"\n", b"\r\n"))
        self.assertIn("current", run("--legacy", "--apply"))
        self.assertFalse(profile.exists())

    def test_refresh_skips_linked_directories(self):
        folder = self.repo / "other"
        folder.mkdir()
        try:
            (self.repo / ".codex").symlink_to(folder, target_is_directory=True)
        except OSError as error:
            self.skipTest(f"Directory links unavailable: {error}")
        script = ROOT / "skills/init-repo/scripts/refresh_verifier.py"
        result = subprocess.run([sys.executable, script, "codex", "--apply"],
                                cwd=self.repo, text=True, capture_output=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("linked path", result.stderr)
        self.assertEqual(list(folder.iterdir()), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
