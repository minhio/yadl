"""Exercise the installed ship helper in real local repositories."""
from contextlib import chdir
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import subprocess
import sys
import tempfile
import unittest

TOOL = Path(__file__).resolve().parents[1] / "skills/ship/scripts/knowledge_index.py"
CATEGORIES = "architecture decisions patterns gotchas review operations".split()
HOME = Path(".agents/knowledge")
INDEX = HOME / "INDEX.md"


def topic(identifier, category="patterns", *, root=HOME, name=None, body="Check the live caller.", **fields):
    path = root / category / (name or identifier + ".md")
    path.parent.mkdir(parents=True, exist_ok=True)
    header = dict(id=identifier, title="Release procedure", category=category, tags=["deploy"],
                  aliases=["publish"], paths=["src/**/release*.py"], related=[], source="test_run",
                  status="active", verified="2026-01-01")
    header.update(fields)
    lines = [f"{k}: {json.dumps(v) if isinstance(v, list) else v}" for k, v in header.items()]
    path.write_bytes(("\n".join(["---", *lines, "---", body]) + "\n").encode())
    return path


def inventory():
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in Path().rglob("*")
            if ".git" not in p.parts and not p.is_symlink() and p.is_file()}


class Project(unittest.TestCase):
    def setUp(self):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(chdir(tmp))
        subprocess.run(["git", "init", "-q"], check=True)

    def cli(self, *args, error=None):
        before = inventory()
        result = subprocess.run([sys.executable, TOOL, *args], capture_output=True, timeout=10)
        self.assertEqual(before, inventory())
        if error:
            self.assertNotEqual(result.returncode, 0)
            self.assertIn(error, result.stderr.decode())
            self.assertFalse(result.stdout)
        else:
            self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout


class KnowledgeIndexTest(Project):
    def test_many_wildcards_with_a_missing_literal(self):
        topic("KB-A", paths=["**/" + "*a" * 30 + "b*"])
        INDEX.write_bytes(self.cli("--render"))
        value = "a" * 60
        self.assertEqual(json.loads(self.cli("--find", "--path", value)), [])
        hit = json.loads(self.cli("--find", "--path", "dir/" + value + "bc"))
        self.assertEqual([row["id"] for row in hit], ["KB-A"])

    def test_categories_validation_and_moves(self):
        self.cli("--check")
        self.assertEqual(self.cli("--render"), b"")
        Path("guide.md").write_text("Unique reference body")
        for i, category in enumerate(CATEGORIES):
            topic(f"KB-{i}", category, pointer="guide.md", title="How | when <script>")
        self.cli("--check", error="stale")
        data = self.cli("--render")
        self.assertEqual(data, self.cli("--render"))
        setup = TOOL.parents[2] / "init-repo/scripts/knowledge_index.py"
        self.assertEqual(subprocess.check_output([sys.executable, setup, "--render"]), data)
        self.assertNotIn(b"Unique reference", data)
        self.assertNotIn(b"<script>", data)
        self.assertEqual(data.count(b"guide.md"), 6)
        INDEX.write_bytes(data)
        self.cli("--check")
        subprocess.run([sys.executable, setup, "--check"], check=True)
        (HOME / "patterns/KB-2.md").rename(HOME / "patterns/renamed.md")
        self.cli("--check", error="stale")
        self.assertIn(b"renamed.md", self.cli("--render"))
        topic("kb-2", "operations")
        self.cli("--render", error="Duplicate")
        (HOME / "operations/kb-2.md").unlink()
        topic("KB-0", "architecture", related=["KB-99"])
        self.cli("--check", error="KB-99")
        topic("KB-0", "architecture", related=[])
        topic("KB-99", "invalid")
        self.cli("--render", error="invalid")

    def test_rank_matches_cycles_retired_and_custom_location(self):
        root = Path("docs/facts")
        opts = ["--root", root.as_posix()]
        self.assertEqual(opts[1], PureWindowsPath("docs/facts").as_posix())
        topic("KB-3", root=root, paths=["src/*.py"], related=["KB-2"])
        topic("KB-2", root=root, related=["KB-3"])
        topic("KB-4", root=root, status="retired")
        topic("KB-1", root=root)
        topic("KB-5", root=root, title="Unrelated", aliases=[], tags=[], paths=[])
        index = root / "INDEX.md"
        index.write_bytes(self.cli(*opts, "--render"))
        self.cli("--root", str(PureWindowsPath("docs/facts")), "--check", error="Unsafe")
        self.cli("--root", PureWindowsPath("docs/facts").as_posix(), "--check")
        def hits(*args):
            return json.loads(self.cli(*opts, "--find", *args))
        rows = hits("PUBLISH", "--path", "src/x/release.py")
        self.assertEqual([r["id"] for r in rows], ["KB-1", "KB-2", "KB-3"])
        self.assertEqual([r["reason"] for r in rows], ["topic+path", "topic+path", "topic"])
        self.assertEqual([r["id"] for r in hits("kb-4")], ["KB-4"])
        self.assertEqual([r["id"] for r in hits("--path", "src/release.py")], ["KB-1", "KB-2", "KB-3"])
        self.assertEqual(hits("--path", "src/dir/a.py"), [])
        self.assertEqual(len(hits("deploy", "--path", "renamed.py")), 3)
        self.assertEqual([r["id"] for r in hits("KB-2", "--expand")], ["KB-2", "KB-3"])
        topic("KB-3", root=root, title="New topic")
        self.cli(*opts, "--find", "publish", error="stale")


class KnowledgeSafetyTest(Project):
    def test_guard_checks_both_prior_files(self):
        args = ["--guard", "patterns/KB-A.md"]
        self.cli(*args, "missing", "missing")
        path = topic("KB-A")
        INDEX.write_bytes(self.cli("--render"))
        digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
        a, b = digest(path), digest(INDEX)
        self.cli(*args, a, b)
        self.cli(*args, "missing", b, error="Conflict")
        self.cli(*args, a, "missing", error="Conflict")
        self.cli("--guard", "review/AGENTS.md", "missing", b, error="Unsafe")
        topic("KB-A", body="Owner edit")
        self.cli(*args, a, b, error="Conflict")
        subprocess.run(["git", "add", "."], check=True)
        path.unlink()
        INDEX.unlink()
        self.cli(*args, "missing", "missing", error="Deleted")

    def test_pointer_and_write_checks(self):
        Path("safe.md").write_text("safe")
        Path(".gitignore").write_text("ignored.md\n")
        Path("nested").mkdir()
        subprocess.run(["git", "init", "-q", "nested"], check=True)
        for name in ["nested/file.md", "ignored.md", "AGENTS.md", ".agents/rules/a.md"]:
            Path(name).parent.mkdir(exist_ok=True, parents=True)
            Path(name).write_bytes(b"protected")
        os.link("AGENTS.md", "alias.md")
        for target in ["../outside.md", "/external.md", "missing.md", "nested/file.md", "ignored.md",
                       "AGENTS.md", "alias.md", ".agents/rules/a.md", "C:/outside.md", "x\\a.md"]:
            with self.subTest(pointer=target):
                topic("KB-A", pointer=target)
                self.cli("--render", error="pointer")
        path = topic("KB-A", pointer="safe.md")
        Path(".gitignore").write_text("ignored.md\ntopic.md\n")
        preview = self.cli("--render")
        INDEX.write_text("Preserve my custom index")
        self.cli("--check", error="stale")
        self.assertEqual(self.cli("--render"), preview)
        self.assertEqual(INDEX.read_text(), "Preserve my custom index")
        INDEX.write_bytes(preview)
        self.cli("--check")
        os.link(path, "extra.md")
        self.cli("--render", error="Unsafe")
        self.cli("--root", ".agents/rules", "--render", error="Unsafe")

    @unittest.skipIf(os.name == "nt", "Needs portable symlink support")
    def test_linked_paths_and_index(self):
        path = topic("KB-A")
        Path("other").mkdir()
        Path("other/doc.md").write_text("untrusted")
        Path("link").symlink_to("other", target_is_directory=True)
        topic("KB-A", pointer="link/doc.md")
        self.cli("--render", error="pointer")
        topic("KB-A")
        INDEX.symlink_to(path.resolve())
        self.cli("--render", error="Unsafe")
        INDEX.unlink()
        (HOME / "review").symlink_to(Path("other").resolve(), target_is_directory=True)
        self.cli("--render", error="Unsafe")
