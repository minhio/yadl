"""Regression tests against disposable Git histories and generated files."""
import contextlib
from functools import partial
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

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

    def bump_patch(self):
        manifest = self.repo / "plugin.json"
        data = json.loads(manifest.read_text(encoding="utf-8"))
        major_minor, patch = data["version"].rsplit(".", 1)
        data["version"] = f"{major_minor}.{int(patch) + 1}"
        manifest.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        subprocess.run([sys.executable, "scripts/sync.py"], cwd=self.repo, check=True)

    def test_patch_bump_after_minor_release(self):
        self.copy_package()
        manifest = self.repo / "plugin.json"
        data = json.loads(manifest.read_text(encoding="utf-8"))
        data["version"] = "0.1.0"
        manifest.write_text(json.dumps(data), encoding="utf-8")
        base = self.commit()
        self.bump_patch()
        self.commit()
        self.check_version(base, 0)
        self.assertEqual(json.loads(manifest.read_text(encoding="utf-8"))["version"], "0.1.1")

    def test_verifier_rollback(self):
        self.copy_package()
        init = self.repo / "skills/init-repo"
        ship = self.repo / "skills/ship"
        history = init / "resources/verifier-history.json"
        template = init / "resources/claude-verifier.template.md"
        rubric = ship / "references/verifier-rubric.md"
        original = rubric.read_bytes()
        restored = template.read_bytes()
        base = self.commit()
        rubric.write_bytes(original + b"\nTemporary release instruction.\n")
        self.bump_patch()
        release = self.commit()
        self.check_version(base, 0)
        superseded = template.read_bytes()
        released = json.loads(history.read_bytes())

        rubric.write_bytes(original)
        self.bump_patch()
        subprocess.run([sys.executable, "scripts/sync.py", "--check"], cwd=self.repo, check=True)
        self.commit()
        self.check_version(release, 0)
        self.assertEqual(template.read_bytes(), restored)
        self.assertEqual(history.read_bytes(), (ship / "resources/verifier-history.json").read_bytes())
        self.assertEqual(json.loads(history.read_bytes())[template.name],
                         released[template.name] + [hashlib.sha256(restored).hexdigest()])
        # The same two transitions in a single PR would include an unreleased draft.
        combined = subprocess.run([sys.executable, "scripts/check_version.py", base],
                                  cwd=self.repo, text=True, capture_output=True)
        self.assertNotEqual(combined.returncode, 0)
        self.assertIn("added 2 digests", combined.stderr)

        profile = self.repo / ".claude/agents/yadl-verifier.md"
        profile.parent.mkdir(parents=True)
        refresh = [sys.executable, init / "scripts/refresh_verifier.py", "claude-code"]
        reminder = [sys.executable, ship / "scripts/check_verifier.py", "claude-code"]
        profile.write_bytes(superseded)
        self.assertIn("outdated", subprocess.check_output(reminder, cwd=self.repo, text=True))
        self.assertIn("refreshed", subprocess.check_output([*refresh, "--apply"], cwd=self.repo, text=True))
        self.assertEqual(profile.read_bytes(), restored)
        self.assertIn("current", subprocess.check_output(refresh, cwd=self.repo, text=True))
        self.assertEqual(subprocess.check_output(reminder, cwd=self.repo, text=True), "")

    def test_new_verifier_template(self):
        self.copy_package()
        base = self.commit()
        resources = self.repo / "skills/init-repo/resources"
        template = resources / "new-verifier.template.md"
        template.write_bytes(b"First profile\n")
        path = resources / "verifier-history.json"
        history = json.loads(path.read_bytes())
        history[template.name] = [hashlib.sha256(template.read_bytes()).hexdigest()]
        path.write_text(json.dumps(history), encoding="utf-8")
        self.bump_patch()
        release = self.commit()
        self.check_version(base, 0)
        synced = json.loads(path.read_bytes())
        self.assertEqual(synced[template.name], history[template.name])
        self.assert_verifier_history(synced)

        # Catch missing history both alongside a valid addition and without a history diff.
        other = resources / "other-verifier.template.md"
        other.write_bytes(b"Another profile\n")
        self.bump_patch()
        self.commit()
        for ref in (base, release):
            with self.subTest(ref=ref):
                res = subprocess.run([sys.executable, "scripts/check_version.py", ref],
                                     cwd=self.repo, text=True, capture_output=True)
                self.assertNotEqual(res.returncode, 0)
                self.assertIn("missing verifier history for 'other-verifier.template.md'", res.stderr)

        other.unlink()
        template.write_bytes(b"Changed without a fingerprint\n")
        self.commit()
        res = subprocess.run([sys.executable, "scripts/check_version.py", release],
                             cwd=self.repo, text=True, capture_output=True)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("does not match committed 'new-verifier.template.md'", res.stderr)

    def test_verifier_history_drift_guard(self):
        self.copy_package()
        base = self.commit()
        self.bump_patch()

        init_hist = self.repo / "skills/init-repo/resources/verifier-history.json"
        mirrors = [self.repo / f"skills/{name}/resources/verifier-history.json"
                   for name in ("quick", "spec", "ship", "review")]
        original_history = json.loads(init_hist.read_text(encoding="utf-8"))

        def run_check(history_obj, *, sync_mirror=True):
            raw = json.dumps(history_obj, indent=2) + "\n"
            init_hist.write_text(raw, encoding="utf-8")
            if sync_mirror:
                for mirror in mirrors:
                    mirror.write_text(raw, encoding="utf-8")
            self.commit()
            return subprocess.run(
                [sys.executable, ROOT / "scripts/check_version.py", base],
                cwd=self.repo, text=True, capture_output=True,
            )

        template = init_hist.with_name("claude-verifier.template.md")
        current = template.read_bytes()
        changed = current + b"\nUpdated instruction.\n"
        d1 = hashlib.sha256(changed).hexdigest()
        d2 = "2" * 64

        unchanged = run_check(original_history)
        self.assertEqual(unchanged.returncode, 0, unchanged.stderr)

        # +1 new trailing digest on an active template passes.
        template.write_bytes(changed)
        plus_one = json.loads(json.dumps(original_history))
        plus_one["claude-verifier.template.md"].append(d1)
        res = run_check(plus_one)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)

        # Neither a no-op nor a claimed rollback without the corresponding template is a release.
        template.write_bytes(current)
        for index, diagnostic in ((-1, "unchanged"), (-2, "does not match")):
            with self.subTest(index=index):
                invalid = json.loads(json.dumps(original_history))
                digests = invalid[template.name]
                digests.append(digests[index])
                res = run_check(invalid)
                self.assertNotEqual(res.returncode, 0)
                self.assertIn(diagnostic, res.stderr)

        # +2 new digests on an active template (accumulated PR draft hashes) fails.
        plus_two = json.loads(json.dumps(original_history))
        plus_two["claude-verifier.template.md"].extend([d1, d2])
        res = run_check(plus_two)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("added 2 digests", res.stderr)

        # Mutating or removing a released base digest fails.
        mutated = json.loads(json.dumps(original_history))
        mutated["claude-verifier.template.md"][0] = d1
        res = run_check(mutated)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("released verifier digests modified or removed", res.stderr)
        shortened = json.loads(json.dumps(original_history))
        shortened["claude-verifier.template.md"].pop()
        res = run_check(shortened)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("released verifier digests modified or removed", res.stderr)

        # Adding a digest to a retired template (no canonical file in resources/) fails.
        retired_added = json.loads(json.dumps(original_history))
        retired_added["agy-verifier.template.md"].append(d1)
        res = run_check(retired_added)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("retired template 'agy-verifier.template.md' cannot add new verifier digests", res.stderr)

        # Even a matching fingerprint cannot turn an unrelated resource into a verifier.
        resource = init_hist.with_name("AGENTS.template.md")
        unrelated = dict(original_history)
        unrelated[resource.name] = [hashlib.sha256(resource.read_bytes()).hexdigest()]
        res = run_check(unrelated)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("not a verifier template", res.stderr)

        # Removing a released template key entirely fails.
        missing_key = json.loads(json.dumps(original_history))
        del missing_key["agy-verifier.template.md"]
        res = run_check(missing_key)
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("missing released verifier history", res.stderr)

        # Drift in any standalone skill must fail even if the initializer is unchanged.
        original = (json.dumps(original_history, indent=2) + "\n").encode()
        for mirror in mirrors:
            mirror.write_bytes(original)
        for mirror in mirrors:
            with self.subTest(mirror=mirror):
                mirror.write_bytes(original + b"\n")
                res = run_check(original_history, sync_mirror=False)
                self.assertNotEqual(res.returncode, 0)
                self.assertIn(f"{mirror.relative_to(self.repo).as_posix()} drifted from", res.stderr)
                mirror.unlink()
                res = run_check(original_history, sync_mirror=False)
                self.assertNotEqual(res.returncode, 0)
                self.assertIn(f"Missing {mirror.relative_to(self.repo).as_posix()}", res.stderr)
                mirror.write_bytes(original)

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
        for name in (".claude-plugin/plugin.json", ".cursor-plugin/plugin.json", "package.json"):
            path = self.repo / name
            data = json.loads(path.read_text(encoding="utf-8"))
            data.update(homepage="stale", license="stale")
            if name == "package.json":
                data["keywords"] = []
            path.write_text(json.dumps(data), encoding="utf-8")
            changed.append(path)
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

    def check_copied_profiles(self, command, reminder, profile, legacy, modern_bytes, legacy_bytes):
        # Copying a profile to the other filename does not change its internal name.
        for content, target, sibling, flags, other_flags in (
            (modern_bytes, profile, legacy, [], ["--legacy"]),
            (legacy_bytes, legacy, profile, ["--legacy"], []),
        ):
            with self.subTest(target=target.name):
                target.write_bytes(content)
                sibling.write_bytes(content)
                preview = subprocess.check_output([*command, *flags], cwd=self.repo, text=True)
                note = reminder()
                applied = subprocess.run([*command, *flags, "--apply"], cwd=self.repo,
                                         text=True, capture_output=True)
                self.assertIn("duplicate YADL profile", preview)
                self.assertEqual(note, "")
                self.assertNotEqual(applied.returncode, 0)
                self.assertIn("duplicate YADL profile", applied.stderr)
                self.assertEqual(target.read_bytes(), content)
                self.assertEqual(sibling.read_bytes(), content)

                # A mismatched name alone never grants permission to change that file.
                target.unlink()
                self.assertEqual(reminder(), "")
                result = subprocess.check_output([*command, *other_flags, "--apply"],
                                                 cwd=self.repo, text=True)
                self.assertIn("preserved", result)
                self.assertEqual(sibling.read_bytes(), content)
                sibling.unlink()

    def test_optional_standalone_verifier_checks_and_codex_refresh(self):
        self.copy_package()
        skills = self.repo / "skills"
        init = skills / "init-repo"
        template = init / "resources/codex-verifier.template.toml"
        profile = self.repo / ".codex/agents/yadl-verifier.toml"
        profile.parent.mkdir(parents=True)
        previous = template.read_bytes()
        profile.write_bytes(previous)
        rubric = skills / "ship/references/verifier-rubric.md"
        rubric.write_bytes(rubric.read_bytes() + b"\nNew instruction.\n")
        self.bump_patch()

        def run(script, *args):
            return subprocess.check_output([sys.executable, script, "codex", *args],
                                           cwd=self.repo, text=True)

        refresh = init / "scripts/refresh_verifier.py"
        self.assertIn("outdated", run(refresh))
        for name in ("quick", "spec", "ship", "review"):
            with self.subTest(skill=name), tempfile.TemporaryDirectory() as tmp:
                standalone = shutil.copytree(skills / name, Path(tmp) / name)
                check = standalone / "scripts/check_verifier.py"
                self.assertNotIn("check_verifier.py", (standalone / "SKILL.md").read_text())
                if name == "ship":
                    full = (standalone / "full.md").read_text()
                    self.assertLess(full.index("After approval"), full.index("./scripts/check_verifier.py"))
                    self.assertNotIn("check_verifier.py", (standalone / "review.md").read_text())
                    self.assertNotIn("check_verifier.py", (standalone / "references/standard.md").read_text())
                self.assertFalse((standalone / "scripts/refresh_verifier.py").exists())
                message = run(check)
                self.assertIn("outdated", message)
                self.assertIn("Ask $init-repo to refresh only this project verifier.", message)
                self.assertEqual(profile.read_bytes(), previous)
                self.assertIn("refreshed", run(refresh, "--apply"))
                self.assertEqual(profile.read_bytes(), template.read_bytes())
                self.assertEqual(run(check), "")
                custom = previous + b"# local rule\n"
                profile.write_bytes(custom)
                self.assertEqual(run(check), "")
                self.assertIn("preserved", run(refresh, "--apply"))
                self.assertEqual(profile.read_bytes(), custom)
                profile.write_bytes(previous)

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
        self.assertIn("Ask init-repo to refresh only this project verifier.", reminder())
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
        duplicate = subprocess.run([*command, "--apply"], cwd=self.repo, text=True, capture_output=True)
        self.assertNotEqual(duplicate.returncode, 0)
        self.assertIn("duplicate YADL profile", duplicate.stderr)
        self.assertEqual(profile.read_bytes(), previous)
        profile.unlink()
        self.assertIn("refreshed", run("--legacy", "--apply"))
        self.assertEqual(reminder(), "")
        expected = template.read_bytes().replace(b"name: yadl-verifier", b"name: verifier")
        self.assertEqual(legacy.read_bytes(), expected.replace(b"\n", b"\r\n"))
        self.assertIn("current", run("--legacy", "--apply"))
        self.assertFalse(profile.exists())
        self.check_copied_profiles(command, reminder, profile, legacy, previous, original)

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

    def assert_verifier_history(self, history):
        # Templates shipped before 0.0.6 already have multiple distinct releases.
        for name in ("agy-verifier.template.md", "claude-verifier.template.md",
                     "codex-verifier.template.toml", "copilot-verifier.agent.template.md",
                     "opencode-verifier.template.md"):
            self.assertGreaterEqual(len(set(history[name])), 2, name)
        for digests in history.values():
            self.assertTrue(digests)

    def test_reminder_ignores_linked_sibling_verifier(self):
        self.copy_package()
        init = self.repo / "skills/init-repo"
        self.assert_verifier_history(json.loads((init / "resources/verifier-history.json").read_bytes()))
        template = init / "resources/claude-verifier.template.md"
        previous = template.read_bytes()
        rubric = self.repo / "skills/ship/references/verifier-rubric.md"
        rubric.write_text(rubric.read_text() + "\nAdditional review check.\n")
        subprocess.run([sys.executable, "scripts/sync.py"], cwd=self.repo, check=True)

        folder = self.repo / ".claude/agents"
        folder.mkdir(parents=True)
        profile = folder / "yadl-verifier.md"
        legacy = folder / "verifier.md"
        external = self.repo / "custom-verifier.md"
        external.write_text("custom reviewer\n")

        def reminder():
            script = self.repo / "skills/ship/scripts/check_verifier.py"
            return subprocess.check_output([sys.executable, script, "claude-code"], cwd=self.repo, text=True)

        profile.write_bytes(previous)
        os.link(external, legacy)
        self.assertIn(str(Path(".claude/agents/yadl-verifier.md")), reminder())
        legacy.unlink()

        try:
            legacy.symlink_to(external)
        except OSError:
            pass
        else:
            self.assertIn(str(Path(".claude/agents/yadl-verifier.md")), reminder())
            legacy.unlink()

        profile.unlink()
        os.link(external, profile)
        legacy.write_bytes(previous.replace(b"name: yadl-verifier", b"name: verifier"))
        self.assertIn(str(Path(".claude/agents/verifier.md")), reminder())

    def prepare_repairs(self):
        self.copy_package()
        init = self.repo / "skills/init-repo"
        previous = (init / "resources/claude-verifier.template.md").read_bytes()
        rubric = self.repo / "skills/ship/references/verifier-rubric.md"
        with rubric.open("a", encoding="utf-8") as stream:
            stream.write("\nAdditional review check.\n")
        subprocess.run([sys.executable, "scripts/sync.py"], cwd=self.repo, check=True)
        fixture = json.loads((ROOT / "tests/fixtures/retired_antigravity_verifiers.json").read_text(encoding="utf-8"))
        retired = (fixture["frontmatter"].format(name="verifier") + fixture["rubrics"]["v0.0.4"]).encode()

        self.enterContext(contextlib.chdir(self.repo))
        self.enterContext(mock.patch.object(sys, "path", [str(init / "scripts"), *sys.path]))
        self.enterContext(mock.patch.dict(sys.modules))
        import check_verifier as check
        import refresh_verifier as repair

        self.reminder = check.reminder
        self.repairs = {}
        for host, action, legacy, content in (
            ("antigravity", repair.retire, True, retired),
            ("claude-code", repair.refresh, False, previous),
        ):
            filename, template = (check.RETIRED | check.PROFILES)[host]
            path = check.project_path(filename, legacy)
            path.parent.mkdir(parents=True)
            path.write_bytes(content)
            sibling = check.sibling_path(path, legacy)
            self.repairs[host] = path, sibling, partial(action, path, template, legacy=legacy)

    def test_sibling_metadata_failure_blocks_repair_but_allows_reminder(self):
        self.prepare_repairs()
        lstat = Path.lstat
        for host, (path, sibling, repair) in self.repairs.items():
            with self.subTest(host=host):
                original = path.read_bytes()
                sibling.write_bytes(b"custom reviewer")

                def deny_metadata(file):
                    if file == sibling:
                        raise PermissionError("cannot inspect sibling")
                    return lstat(file)

                with mock.patch.object(Path, "lstat", deny_metadata), mock.patch("builtins.print") as note:
                    self.reminder(host)
                    note.assert_called_once()
                    self.assertIn("unreadable sibling", repair(apply=False))
                    with self.assertRaisesRegex(ValueError, "unreadable sibling"):
                        repair(apply=True)
                self.assertEqual(path.read_bytes(), original)

    def test_unresolved_sibling_alias_blocks_retirement(self):
        self.prepare_repairs()
        path, sibling, retire = self.repairs["antigravity"]
        try:
            sibling.symlink_to(path.name)
        except OSError as error:
            self.skipTest(f"Symlinks unavailable: {error}")
        stat = Path.stat

        def deny_resolution(file, **kwargs):
            if file == sibling and kwargs.get("follow_symlinks", True):
                raise PermissionError("cannot resolve link")
            return stat(file, **kwargs)

        with mock.patch.object(Path, "stat", deny_resolution), mock.patch("builtins.print") as note:
            self.reminder("antigravity")
            note.assert_called_once()
            with self.assertRaisesRegex(ValueError, "unreadable sibling"):
                retire(apply=True)
        self.assertTrue(sibling.samefile(path))

    def test_edit_during_final_sibling_read_survives_repair(self):
        self.prepare_repairs()
        read_bytes = Path.read_bytes
        for host, (path, sibling, repair) in self.repairs.items():
            with self.subTest(host=host):
                sibling.write_bytes(b"custom reviewer")
                reads = 0

                def edit_during_read(file):
                    nonlocal reads
                    if file == sibling:
                        reads += 1
                        if reads == 2:
                            path.write_bytes(b"local edit")
                    return read_bytes(file)

                with mock.patch.object(Path, "read_bytes", edit_during_read):
                    with self.assertRaisesRegex(ValueError, "profile changed during repair"):
                        repair(apply=True)
                self.assertEqual(path.read_bytes(), b"local edit")
                self.assertEqual(set(path.parent.iterdir()), {path, sibling})

    def test_retire_recognized_antigravity_verifiers(self):
        self.copy_package()
        init = self.repo / "skills/init-repo"
        fixture = json.loads((ROOT / "tests/fixtures/retired_antigravity_verifiers.json").read_text(encoding="utf-8"))
        frontmatter = fixture["frontmatter"]
        rubrics = fixture["rubrics"]
        v001_legacy = (frontmatter.format(name="verifier") + rubrics["v0.0.1"]).encode("utf-8")
        v004_profile = (frontmatter.format(name="yadl-verifier") + rubrics["v0.0.4"]).encode("utf-8")
        v004_legacy = (frontmatter.format(name="verifier") + rubrics["v0.0.4"]).encode("utf-8")
        expected_digests = [
            hashlib.sha256((frontmatter.format(name="yadl-verifier") + rubrics[ver]).encode("utf-8")).hexdigest()
            for ver in ("v0.0.1", "v0.0.4")
        ]
        history_path = init / "resources/verifier-history.json"
        self.assertEqual(
            json.loads(history_path.read_text(encoding="utf-8"))["agy-verifier.template.md"],
            expected_digests,
        )

        # Future rubric updates + sync must preserve frozen historical Antigravity fingerprints.
        rubric = self.repo / "skills/ship/references/verifier-rubric.md"
        rubric.write_text(rubric.read_text(encoding="utf-8") + "\nFuture review requirement.\n", encoding="utf-8")
        subprocess.run([sys.executable, "scripts/sync.py"], cwd=self.repo, check=True)
        for synced_history in (history_path, self.repo / "skills/ship/resources/verifier-history.json"):
            self.assertEqual(
                json.loads(synced_history.read_text(encoding="utf-8"))["agy-verifier.template.md"],
                expected_digests,
            )

        command = [sys.executable, init / "scripts/refresh_verifier.py", "antigravity"]

        def run(*flags):
            return subprocess.check_output([*command, *flags], cwd=self.repo, text=True)

        def run_raw(*flags):
            return subprocess.run([*command, *flags], cwd=self.repo, text=True, capture_output=True)

        def reminder():
            script = self.repo / "skills/ship/scripts/check_verifier.py"
            return subprocess.check_output([sys.executable, script, "antigravity"], cwd=self.repo, text=True)

        folder = self.repo / ".agents/agents"
        profile = folder / "yadl-verifier.md"
        legacy = folder / "verifier.md"
        self.assertIn("missing", run("--apply"))
        self.assertEqual(reminder(), "")
        self.assertFalse(folder.exists())

        # Duplicate managed profiles (v0.0.1 legacy + v0.0.4 yadl-verifier) preserve both on default and --legacy.
        folder.mkdir(parents=True)
        self.check_copied_profiles(command, reminder, profile, legacy, v004_profile, v001_legacy)
        legacy.write_bytes(v001_legacy)
        profile.write_bytes(v004_profile)
        self.assertEqual(reminder(), "")
        self.assertIn("duplicate YADL profile", run())
        self.assertIn("duplicate YADL profile", run("--legacy"))
        for flags in (("--apply",), ("--legacy", "--apply")):
            res = run_raw(*flags)
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("duplicate YADL profile", res.stderr)
            self.assertEqual(profile.read_bytes(), v004_profile)
            self.assertEqual(legacy.read_bytes(), v001_legacy)

        # Unreadable regular sibling blocks retirement on both default and --legacy while keeping reminders permissive.
        legacy.write_bytes(v001_legacy)
        profile.write_bytes(v004_profile)
        sys.path.insert(0, str(init / "scripts"))
        try:
            import refresh_verifier as rv
            orig_read = Path.read_bytes

            def deny_legacy(self_path):
                if self_path.name == "verifier.md":
                    raise PermissionError("unreadable sibling")
                return orig_read(self_path)

            def deny_profile(self_path):
                if self_path.name == "yadl-verifier.md":
                    raise PermissionError("unreadable sibling")
                return orig_read(self_path)

            old_cwd = Path.cwd()
            os.chdir(self.repo)
            try:
                with mock.patch.object(Path, "read_bytes", deny_legacy):
                    self.assertIn("unreadable sibling profile", rv.retire(Path(".agents/agents/yadl-verifier.md"),
                                                                          "agy-verifier.template.md", False, False))
                    with self.assertRaisesRegex(ValueError, "unreadable sibling profile"):
                        rv.retire(Path(".agents/agents/yadl-verifier.md"), "agy-verifier.template.md", True, False)
                with mock.patch.object(Path, "read_bytes", deny_profile):
                    self.assertIn("unreadable sibling profile", rv.retire(Path(".agents/agents/verifier.md"),
                                                                          "agy-verifier.template.md", False, True))
                    with self.assertRaisesRegex(ValueError, "unreadable sibling profile"):
                        rv.retire(Path(".agents/agents/verifier.md"), "agy-verifier.template.md", True, True)
            finally:
                os.chdir(old_cwd)
        finally:
            sys.path.pop(0)
            sys.modules.pop("refresh_verifier", None)
            sys.modules.pop("check_verifier", None)

        legacy.chmod(0)
        try:
            try:
                legacy.read_bytes()
                chmod_denies_read = False
            except PermissionError:
                chmod_denies_read = True
            if chmod_denies_read:
                self.assertIn(str(Path(".agents/agents/yadl-verifier.md")), reminder())
                self.assertIn("unreadable sibling profile", run())
                res = run_raw("--apply")
                self.assertNotEqual(res.returncode, 0)
                self.assertIn("unreadable sibling profile", res.stderr)
                self.assertTrue(profile.exists())
                self.assertTrue(legacy.exists())
        finally:
            legacy.chmod(0o600)

        if chmod_denies_read:
            profile.chmod(0)
            try:
                self.assertIn(str(Path(".agents/agents/verifier.md")), reminder())
                self.assertIn("unreadable sibling profile", run("--legacy"))
                res = run_raw("--legacy", "--apply")
                self.assertNotEqual(res.returncode, 0)
                self.assertIn("unreadable sibling profile", res.stderr)
                self.assertTrue(profile.exists())
                self.assertTrue(legacy.exists())
            finally:
                profile.chmod(0o600)

        # Custom sibling preserved on default retirement.
        custom_legacy = b"---\nname: verifier\ndescription: Custom\ntools:\n  - read_file\n---\n# Custom\n"
        legacy.write_bytes(custom_legacy)
        self.assertIn("retired", run())
        note = reminder()
        self.assertIn("retired", note)
        self.assertIn("init-repo", note)
        self.assertIn(str(Path(".agents/agents/yadl-verifier.md")), note)
        self.assertNotIn(str(Path(".agents/agents/verifier.md")), note)
        self.assertIn("removed retired profile", run("--apply"))
        self.assertFalse(profile.exists())
        self.assertEqual(reminder(), "")
        self.assertIn("preserved", run("--legacy", "--apply"))
        self.assertEqual(legacy.read_bytes(), custom_legacy)

        # Custom sibling preserved on --legacy retirement.
        custom_profile = b"---\nname: yadl-verifier\ndescription: Custom\ntools:\n  - read_file\n---\n# Custom\n"
        profile.write_bytes(custom_profile)
        legacy.write_bytes(v001_legacy)
        self.assertIn("retired", run("--legacy"))
        note = reminder()
        self.assertIn("retired", note)
        self.assertIn("init-repo", note)
        self.assertIn(str(Path(".agents/agents/verifier.md")), note)
        self.assertNotIn(str(Path(".agents/agents/yadl-verifier.md")), note)
        self.assertIn("preserved", run("--apply"))
        self.assertEqual(profile.read_bytes(), custom_profile)
        self.assertIn("removed retired profile", run("--legacy", "--apply"))
        self.assertFalse(legacy.exists())
        self.assertEqual(profile.read_bytes(), custom_profile)
        self.assertEqual(reminder(), "")
        profile.unlink()

        # Linked sibling files (hardlink and symlink) preserved on both default and --legacy paths.
        external = self.repo / "external-verifier.md"
        external.write_text("custom external reviewer\n", encoding="utf-8")

        profile.write_bytes(v004_profile)
        os.link(external, legacy)
        self.assertIn(str(Path(".agents/agents/yadl-verifier.md")), reminder())
        self.assertIn("removed retired profile", run("--apply"))
        self.assertFalse(profile.exists())
        self.assertTrue(legacy.exists())
        legacy.unlink()

        os.link(external, profile)
        legacy.write_bytes(v004_legacy)
        self.assertIn(str(Path(".agents/agents/verifier.md")), reminder())
        self.assertIn("removed retired profile", run("--legacy", "--apply"))
        self.assertFalse(legacy.exists())
        self.assertTrue(profile.exists())
        profile.unlink()

        try:
            legacy.symlink_to(external)
        except OSError:
            pass
        else:
            # Unrelated external symlinks allow retirement on both default and --legacy paths.
            profile.write_bytes(v004_profile)
            self.assertIn(str(Path(".agents/agents/yadl-verifier.md")), reminder())
            self.assertIn("removed retired profile", run("--apply"))
            self.assertFalse(profile.exists())
            self.assertTrue(legacy.is_symlink())
            legacy.unlink()

            profile.symlink_to(external)
            legacy.write_bytes(v001_legacy)
            self.assertIn(str(Path(".agents/agents/verifier.md")), reminder())
            self.assertIn("removed retired profile", run("--legacy", "--apply"))
            self.assertFalse(legacy.exists())
            self.assertTrue(profile.is_symlink())
            profile.unlink()

            # Sibling symlinks targeting the retirement candidate (direct or chained) preserve both without dangling.
            profile.write_bytes(v004_profile)
            legacy.symlink_to("yadl-verifier.md")
            self.assertEqual(reminder(), "")
            self.assertIn("linked sibling alias", run())
            res = run_raw("--apply")
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("linked sibling alias", res.stderr)
            self.assertTrue(profile.exists())
            self.assertTrue(legacy.is_symlink() and legacy.exists())
            legacy.unlink()

            hop = folder / "hop.md"
            hop.symlink_to("yadl-verifier.md")
            legacy.symlink_to("hop.md")
            self.assertEqual(reminder(), "")
            res = run_raw("--apply")
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("linked sibling alias", res.stderr)
            self.assertTrue(profile.exists())
            self.assertTrue(legacy.is_symlink() and legacy.exists())
            legacy.unlink()
            hop.unlink()
            profile.unlink()

            legacy.write_bytes(v001_legacy)
            profile.symlink_to("verifier.md")
            self.assertEqual(reminder(), "")
            self.assertIn("linked sibling alias", run("--legacy"))
            res = run_raw("--legacy", "--apply")
            self.assertNotEqual(res.returncode, 0)
            self.assertIn("linked sibling alias", res.stderr)
            self.assertTrue(legacy.exists())
            self.assertTrue(profile.is_symlink() and profile.exists())
            profile.unlink()
            legacy.unlink()


if __name__ == "__main__":
    unittest.main(verbosity=2)
