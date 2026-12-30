#!/usr/bin/env python3
"""Static integrity & multi-harness invariant checks for the YADL package."""

import json
import pathlib
import re
import subprocess
import tempfile
import unittest
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent.parent

ALLOWED_AGY_PLUGIN_KEYS = {
    "$schema",
    "name",
    "displayName",
    "version",
    "author",
    "repository",
    "homepage",
    "license",
    "description",
    "keywords",
    "logo",
    "suggestedPrompts",
    "disabled",
}

EXPECTED_SKILLS = {"init-repo", "quick", "spec", "ship", "review"}
EXPECTED_HARNESS_KEYWORDS = {
    "antigravity",
    "claude-code",
    "codex",
    "cursor",
    "github-copilot",
    "opencode",
    "pi",
}
LF_EXTENSIONS = {".md", ".json", ".toml", ".sh", ".py", ".yml", ".svg"}
# Match the destination directly so label markup and earlier fences cannot hide it.
# Literal inline examples in code are checked too. See CONTRIBUTING.md.
INLINE_PATH = re.compile(r"\]\(\s*(?:<([^>\n]+)>|([^\s)]+))(?=\s|\))")


def packaged_files(root=ROOT):
    raw = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=root, text=True,
    )
    # The index still lists the old paths of unstaged moves and deletions.
    paths = (root / name for name in raw.split("\0") if name)
    return [path for path in paths if path.is_file()]


def url_destination(path, parent, boundary):
    # ".." removes one URL segment, even when it is empty or contains %2F.
    parts = list(parent.relative_to(boundary).parts)
    for segment in path.split("/"):
        part = urllib.parse.unquote(segment)
        if part == "..":
            if not parts:
                return None
            parts.pop()
        elif part != ".":
            parts.append(part)
    # Decoding the remaining URL can expose more parent directories.
    decoded = "/".join(parts).lstrip("/")
    return (boundary / decoded).resolve()


def markdown_file_errors(document, root):
    relative = document.relative_to(root)
    boundary = root
    if len(relative.parts) >= 3 and relative.parts[0] == "skills":
        boundary = root / "skills" / relative.parts[1]
    resolved_boundary = boundary.resolve()
    for angled, bare in INLINE_PATH.findall(document.read_text(encoding="utf-8")):
        target = angled or bare
        try:
            url = urllib.parse.urlsplit(target)
            if url.scheme in {"http", "https"}:
                # A scheme alone can still resolve relative to the current page.
                host = url.hostname
                if not host or "\\" in url.netloc:
                    raise ValueError("invalid authority")
                # urlsplit checks bracketed IPv6. Check other hosts as IDNA names.
                if ":" not in host:
                    domain = urllib.parse.unquote(host).encode("idna")
                    if not re.fullmatch(rb"[\w.-]+", domain):
                        raise ValueError("invalid hostname")
                _ = url.port  # urlsplit defers port validation until access.
                continue
        except ValueError:
            yield f"{relative}: malformed URL {target!r}"
            continue
        if url.scheme in {"mailto", "conversation", "customization"}:
            continue
        raw = urllib.parse.unquote(url.path)
        # Windows anchors also cover Unix roots, single backslashes and UNC paths.
        # urlsplit consumes the leading // even when the authority is empty.
        if url.scheme or url.netloc or target.startswith("//") or pathlib.PureWindowsPath(raw).anchor:
            yield f"{relative}: {target!r} is not a relative path"
            continue
        if "\\" in raw:
            yield f"{relative}: use forward slashes in {target!r}"
            continue
        if not raw:
            continue
        destinations = (
            (document.parent / raw).resolve(),
            url_destination(url.path, document.parent, boundary),
        )
        if any(p is None or not p.is_relative_to(resolved_boundary) for p in destinations):
            yield f"{relative}: {target!r} escapes {boundary.name}"
        elif not all(p.exists() for p in destinations):
            yield f"{relative}: missing {target!r}"
        elif raw.endswith(("/", "/.", "/..")) and not all(p.is_dir() for p in destinations):
            yield f"{relative}: expected directory {target!r}"


def strict_json(text):
    def unique(pairs):
        data = dict(pairs)
        if len(pairs) != len(data):
            raise ValueError("Duplicate JSON key")
        return data

    def invalid(value):
        raise ValueError(f"Non-finite JSON constant {value}")

    return json.loads(text, object_pairs_hook=unique, parse_constant=invalid)


class PackageIntegrityTest(unittest.TestCase):
    def test_all_json_files_parse_strictly(self):
        json_files = [p for p in packaged_files() if p.suffix == ".json"]
        for manifest in ("plugin.json", "package.json", ".claude-plugin/plugin.json",
                         ".claude-plugin/marketplace.json", ".cursor-plugin/plugin.json",
                         ".cursor-plugin/marketplace.json"):
            self.assertIn(ROOT / manifest, json_files)
        for path in json_files:
            with self.subTest(file=path.relative_to(ROOT)):
                data = strict_json(path.read_text(encoding="utf-8"))
                self.assertIsInstance(data, (dict, list))
        for bad in ('{"a":0,"a":1}', '[NaN]', '[Infinity]', '[-Infinity]'):
            with self.assertRaises(ValueError):
                strict_json(bad)

    def test_agy_plugin_manifest_schema(self):
        data = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        unknown = set(data.keys()) - ALLOWED_AGY_PLUGIN_KEYS
        self.assertEqual(
            unknown,
            set(),
            f"Unknown top-level keys in plugin.json: {sorted(unknown)}",
        )
        self.assertEqual(data.get("$schema"), "https://antigravity.google/schemas/v1/plugin.json")
        self.assertEqual(data.get("license"), "MIT")
        keywords = data.get("keywords", [])
        self.assertTrue(isinstance(keywords, list) and EXPECTED_HARNESS_KEYWORDS <= set(keywords))
        self.assertRegex(data["name"], r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
        logo = data.get("logo")
        self.assertTrue(logo and not logo.startswith(("/", "http://", "https://")))
        self.assertTrue((ROOT / logo).is_file(), f"Missing logo asset: {logo}")
        prompts = data.get("suggestedPrompts", [])
        self.assertLessEqual(len(prompts), 3)
        for prompt in prompts:
            self.assertTrue(isinstance(prompt, str) and prompt.strip())

    def test_semver_and_marketplace_version_invariants(self):
        semver_re = re.compile(r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$")
        primary = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
        version = primary.get("version", "")
        self.assertRegex(
            version,
            semver_re,
            f"plugin.json version {version!r} must be strict MAJOR.MINOR.PATCH SemVer",
        )
        shared_keys = ("name", "version", "description", "author", "homepage", "license")
        for rel in (".claude-plugin/plugin.json", ".cursor-plugin/plugin.json", "package.json"):
            data = json.loads((ROOT / rel).read_text(encoding="utf-8"))
            for key in shared_keys:
                self.assertEqual(
                    data.get(key),
                    primary.get(key),
                    f"{rel} {key!r} {data.get(key)!r} drifted from plugin.json {primary.get(key)!r}",
                )
        pkg = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
        self.assertEqual(pkg.get("keywords"), primary.get("keywords"))
        self.assertTrue(EXPECTED_HARNESS_KEYWORDS <= set(pkg.get("keywords", [])))
        for mp_rel in (".claude-plugin/marketplace.json", ".cursor-plugin/marketplace.json"):
            mp = json.loads((ROOT / mp_rel).read_text(encoding="utf-8"))
            entry = (mp.get("plugins") or [{}])[0]
            self.assertNotIn(
                "version",
                entry,
                f"{mp_rel} plugins[0] must omit 'version' so plugin.json remains authoritative without validator warnings",
            )
        major = version.split(".", 1)[0]
        security_md = (ROOT / "SECURITY.md").read_text(encoding="utf-8")
        self.assertIn(
            f"`{major}.x` (`main`)",
            security_md,
            f"SECURITY.md supported version must match current major version `{major}.x`",
        )

    def test_packaged_files_after_unstaged_moves(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=root, check=True)
            readme = root / "README.md"
            readme.write_text("[guide](guide.md)\n", encoding="utf-8")
            guide = root / "guide.md"
            guide.touch()
            deleted = root / "deleted.md"
            deleted.touch()
            subprocess.run(["git", "add", "."], cwd=root, check=True)

            moved = guide.rename(root / "moved.md")
            deleted.unlink()
            (root / ".gitignore").write_text("ignored.md\n", encoding="utf-8")
            (root / "ignored.md").touch()
            self.assertCountEqual(packaged_files(root), [readme, moved, root / ".gitignore"])
            self.assertEqual(list(markdown_file_errors(readme, root)), ["README.md: missing 'guide.md'"])
            readme.write_text("[guide](moved.md)\n", encoding="utf-8")
            self.assertEqual(list(markdown_file_errors(readme, root)), [])

    def test_gitattributes_lf_coverage(self):
        gitattributes = (ROOT / ".gitattributes").read_text(encoding="utf-8")
        self.assertNotIn("skills/ship/scripts/check_verifier.py", gitattributes)
        for ext in sorted(LF_EXTENSIONS):
            self.assertRegex(gitattributes, rf"(?m)^\*{re.escape(ext)}\s+text\s+eol=lf\s*$")
        covered = [p for p in packaged_files() if p.suffix in LF_EXTENSIONS]
        self.assertEqual({p.suffix for p in covered}, LF_EXTENSIONS)
        rel_paths = [p.relative_to(ROOT).as_posix() for p in covered]
        output = subprocess.check_output(
            ["git", "check-attr", "eol", "--", *rel_paths],
            cwd=ROOT, text=True,
        )
        lines = [line for line in output.splitlines() if line]
        self.assertEqual(len(lines), len(rel_paths))
        for line in lines:
            self.assertTrue(line.endswith(": eol: lf"), f"Expected LF eol attribute: {line}")
        for path in covered:
            self.assertNotIn(b"\r\n", path.read_bytes(), f"CRLF bytes found in {path.relative_to(ROOT)}")

    def test_no_bundled_always_on_rules(self):
        self.assertFalse(
            (ROOT / "rules").exists(),
            "Hard Invariant 1 violated: plugin rules/ directory must not exist.",
        )
        for forbidden_root_rule in ("AGENTS.md", "agents.md", "CLAUDE.md"):
            self.assertFalse(
                (ROOT / forbidden_root_rule).exists(),
                f"Unexpected root rule file {forbidden_root_rule}; keep maintainer rules in .agents/rules/maintainer.md.",
            )

    def assert_no_hooks(self, root):
        for host in (".claude-plugin", ".cursor-plugin"):
            manifest = json.loads((root / host / "plugin.json").read_text(encoding="utf-8"))
            self.assertNotIn("hooks", manifest, host)
        for path in ("hooks.json", "hooks/hooks.json"):
            self.assertFalse((root / path).exists(), path)

    def test_plugins_do_not_register_command_hooks(self):
        self.assert_no_hooks(ROOT)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            for host in (".claude-plugin", ".cursor-plugin"):
                (root / host).mkdir()
                (root / host / "plugin.json").write_text("{}")
            self.assert_no_hooks(root)
            (root / ".cursor-plugin/plugin.json").write_text('{"hooks": {}}')
            with self.assertRaisesRegex(AssertionError, "hooks"):
                self.assert_no_hooks(root)

    def test_minimal_project_guidance_and_optional_assets(self):
        init = ROOT / "skills/init-repo"
        default = (init / "resources/AGENTS.template.md").read_text(encoding="utf-8")
        self.assertIn("{{CMD_VERIFY}}", default)
        self.assertIn("{{CMD_TEST_SCOPED}}", default)
        for path in ("specs/", "docs/", ".agents/", ".yadl/", "yadl-verifier"):
            self.assertNotIn(path, default)

        # Basic setup and discussion can run without opening advanced instructions.
        for skill, optional, refs in [
            ("init-repo", "## 4.", ("setup.md", "verifiers.md")),
            ("spec", "## Draft and hand off", ("draft.md",)),
        ]:
            with self.subTest(skill=skill):
                folder = ROOT / "skills" / skill
                entry = (folder / "SKILL.md").read_text(encoding="utf-8")
                basic, marker, advanced = entry.partition(optional)
                self.assertTrue(marker)
                for ref in refs:
                    self.assertNotIn(ref, basic)
                    self.assertIn(f"./references/{ref}", advanced)
                    self.assertTrue((folder / "references" / ref).is_file())
                for tool in ("refresh_verifier.py", "knowledge_index.py", "plan.template.json"):
                    self.assertNotIn(tool, basic)

    def test_review_install_closure(self):
        review = ROOT / "skills/review"
        required = {"SKILL.md", "references/reader-brief.md", "references/inspection.md",
                    "references/reader.md", "references/report.md", "references/knowledge.md",
                    "scripts/check_verifier.py", "resources/verifier-history.json",
                    "references/lessons.md", "scripts/check_review.py", "scripts/review_snapshot.py"}
        files = {path.relative_to(review).as_posix() for path in packaged_files()
                 if review in path.parents}
        self.assertFalse(required - files)
        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            skill = root / "skills/review"
            for rel in required:
                (skill / rel).parent.mkdir(parents=True, exist_ok=True)
                (skill / rel).write_bytes((review / rel).read_bytes())
            for document in skill.rglob("*.md"):
                with self.subTest(document=document.relative_to(skill)):
                    self.assertFalse(list(markdown_file_errors(document, root)))
            # The short assignment must be usable without loading formal reporting.
            brief = skill / "references/reader-brief.md"
            self.assertLessEqual(len(brief.read_text(encoding="utf-8").split()), 300)
            guide = skill / "references/report.md"
            (skill / "scripts/check_review.py").unlink()
            self.assertTrue(list(markdown_file_errors(guide, root)))
            guide.unlink()
            (skill / "references/reader.md").unlink()
            self.assertFalse(list(markdown_file_errors(brief, root)))
            (skill / "references/inspection.md").unlink()
            self.assertTrue(list(markdown_file_errors(brief, root)))
            guide.write_text("[bad](../../ship/SKILL.md)")
            self.assertTrue(list(markdown_file_errors(guide, root)))

    def test_skills_self_containment_and_frontmatter(self):
        all_skill_mds = sorted(path for path in packaged_files() if path.name == "SKILL.md")
        expected_paths = sorted(
            ROOT / "skills" / name / "SKILL.md" for name in EXPECTED_SKILLS
        )
        self.assertEqual(
            all_skill_mds,
            expected_paths,
            f"Unexpected SKILL.md locations: {[str(p.relative_to(ROOT)) for p in all_skill_mds]}",
        )

        for skill_md in all_skill_mds:
            skill_dir = skill_md.parent.resolve()
            skill_name = skill_dir.name
            text = skill_md.read_text(encoding="utf-8")
            with self.subTest(skill=skill_name):
                self.assertTrue(
                    text.startswith("---\n"),
                    f"{skill_md} missing opening YAML frontmatter delimiter",
                )
                end_idx = text.find("\n---\n", 4)
                self.assertGreater(
                    end_idx, 4, f"{skill_md} missing closing YAML frontmatter delimiter"
                )
                frontmatter = text[4:end_idx]
                self.assertRegex(
                    frontmatter, rf"(?m)^name:\s*{re.escape(skill_name)}\s*$"
                )
                self.assertRegex(frontmatter, r"(?m)^description:\s*\S+")

        init_text = (ROOT / "skills" / "init-repo" / "SKILL.md").read_text(encoding="utf-8")
        section_5 = init_text.split("## 5. ", 1)[1].split("\n## ", 1)[0]
        self.assertIn("review", section_5)
        asset_subdirs = {
            child.name
            for name in ("quick", "spec", "ship", "review")
            for child in (ROOT / "skills" / name).iterdir()
            if child.is_dir() and child.name != "__pycache__"
        }
        self.assertEqual(asset_subdirs, {"references", "resources", "scripts"})
        for subdir in sorted(asset_subdirs):
            self.assertIn(
                subdir,
                section_5,
                f"init-repo Section 5 must mention bundled skill asset directory {subdir!r}",
            )

    def test_markdown_file_links(self):
        documents = [p for p in packaged_files() if p.suffix == ".md"]
        self.assertIn(ROOT / "README.md", documents)
        for document in documents:
            with self.subTest(document=document.relative_to(ROOT)):
                self.assertEqual(list(markdown_file_errors(document, ROOT)), [])

        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn("](https://learn.chatgpt.com/docs/build-skills)", readme)
        self.assertIn("](https://learn.chatgpt.com/docs/agent-configuration/subagents)", readme)
        self.assertNotIn("developers.openai.com/codex", readme)
        self.assertIn("Python 3.12 or newer", readme)

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            guide = root / "skills/ship/references/guide.md"
            guide.parent.mkdir(parents=True)
            (root / "README.md").touch()
            skill = guide.parent.parent / "SKILL.md"
            (guide.parent / "subdir").mkdir()
            for target in (
                "references%2Fsubdir/../../SKILL.md",
                "references%2fsubdir/%2E./.%2e/SKILL.md?plain=1#intro",
                "references%2Fsubdir/../..%2fSKILL.md",
                "..%2FSKILL.md",
            ):
                with self.subTest(target=target):
                    skill.write_text(f"[link]({target})\n", encoding="utf-8")
                    self.assertEqual(list(markdown_file_errors(skill, root)), [
                        f"{skill.relative_to(root)}: {target!r} escapes ship",
                    ])
            skill.write_text(
                "[dir](references%2F) [nested](references%2fsubdir/)\n"
                "[parent](references%2F/../SKILL.md)\n",
                encoding="utf-8",
            )
            self.assertEqual(list(markdown_file_errors(skill, root)), [])
            with self.subTest("a browser keeps empty URL segments"):
                skill.write_text("[missing](references//../SKILL.md)\n", encoding="utf-8")
                self.assertEqual(list(markdown_file_errors(skill, root)), [
                    f"{skill.relative_to(root)}: missing 'references//../SKILL.md'",
                ])
            with self.subTest("only the decoded filesystem path exists"):
                guide.write_text("[missing](..%2Freferences/../SKILL.md)\n", encoding="utf-8")
                self.assertEqual(list(markdown_file_errors(guide, root)), [
                    f"{guide.relative_to(root)}: missing '..%2Freferences/../SKILL.md'",
                ])
            with self.subTest("only the decoded filesystem path is a directory"):
                (guide.parent / "SKILL.md").mkdir()
                skill.write_text("[file](references%2Fsubdir/../SKILL.md/)\n", encoding="utf-8")
                self.assertEqual(list(markdown_file_errors(skill, root)), [
                    f"{skill.relative_to(root)}: expected directory 'references%2Fsubdir/../SKILL.md/'",
                ])
            guide.write_text(
                "[local](../SKILL.md?plain=1#usage) [anchor](#intro) [web](https://example.org/)\n"
                "- ```sh\n  echo ok\n  ```\n\n"
                "[`outside`](../../../README.md) [encoded](%2e%2e/../../README.md)\n"
                "![image](missing.svg) `[example](missing.md)`\n",
                encoding="utf-8",
            )
            name = guide.relative_to(root)
            self.assertEqual(list(markdown_file_errors(guide, root)), [
                f"{name}: '../../../README.md' escapes ship",
                f"{name}: '%2e%2e/../../README.md' escapes ship",
                f"{name}: missing 'missing.svg'",
                f"{name}: missing 'missing.md'",
            ])
            for target in (
                "https:../../README.md", "https:/README.md", "https://", "http://:80",
                "https://bad host/", "https://[bad", "http://example.org:bad/",
                "https://bad..host/", "https://%2F/", r"https://\@example.org/",
            ):
                with self.subTest(target=target):
                    link = f"<{target}>" if " " in target else target
                    guide.write_text(f"[web]({link})\n", encoding="utf-8")
                    self.assertEqual(list(markdown_file_errors(guide, root)), [
                        f"{name}: malformed URL {target!r}",
                    ])
            guide.write_text(
                "[web](http://localhost:8080/) [ipv6](https://[::1]/) [mail](mailto:a@example.org)\n"
                "[international](https://bücher.example/) [port](https://example.org:443/)\n"
                "[chat](conversation:123) [settings](customization:skills)\n",
                encoding="utf-8",
            )
            self.assertEqual(list(markdown_file_errors(guide, root)), [])
            for target in (
                "guide.md/", "guide.md%2F", "guide.md/#intro", "guide.md%2f#intro",
                "../SKILL.md/.", "../SKILL.md/%2e", "../SKILL.md%2F%2E?plain=1#usage",
                "../SKILL.md/child/%2e%2e",
            ):
                with self.subTest(target=target):
                    guide.write_text(f"[file]({target})\n", encoding="utf-8")
                    self.assertEqual(list(markdown_file_errors(guide, root)), [
                        f"{name}: expected directory {target!r}",
                    ])
            guide.write_text(
                "[dir](../references/) [encoded](../references%2F#intro)\n"
                "[dot](../references/.) [encoded](../references/%2e)\n",
                encoding="utf-8",
            )
            self.assertEqual(list(markdown_file_errors(guide, root)), [])
            for target in ("guide.md%5C", "guide.md%5C%2E", r"guide.md\.", "../references%5C%2E"):
                with self.subTest(target=target):
                    guide.write_text(f"[local]({target})\n", encoding="utf-8")
                    self.assertEqual(list(markdown_file_errors(guide, root)), [
                        f"{name}: use forward slashes in {target!r}",
                    ])
            for target in (
                skill.as_uri(), skill.as_posix(), "/README.md", "%2fREADME.md",
                "//host/share", "//", "//#fragment", r"\README.md", "%5cREADME.md", "C%3A/README.md",
                "unknown:../SKILL.md",
            ):
                with self.subTest(target=target):
                    guide.write_text(f"[local](<{target}>)\n", encoding="utf-8")
                    self.assertEqual(list(markdown_file_errors(guide, root)), [
                        f"{name}: {target!r} is not a relative path",
                    ])

    def test_pi_package_manifest_paths_exist(self):
        pkg = json.loads((ROOT / "package.json").read_text(encoding="utf-8"))
        pi_cfg = pkg.get("pi") or {}
        skills = pi_cfg.get("skills") or []
        self.assertNotIn("extensions", pi_cfg)
        self.assertCountEqual(skills, [f"./skills/{name}/SKILL.md" for name in EXPECTED_SKILLS])
        for rel in skills:
            self.assertTrue(
                (ROOT / rel).is_file(), f"Missing file referenced in package.json pi: {rel}"
            )

    def test_verifier_agent_readonly_frontmatter(self):
        agy_discovered = sorted([*(ROOT / "agents").glob("*.md"), *(ROOT / "agents").glob("*/agent.md")])
        self.assertEqual(
            agy_discovered,
            [],
            f"Antigravity must discover zero bundled agents (found {[str(p.relative_to(ROOT)) for p in agy_discovered]})",
        )
        self.assertFalse(
            (ROOT / "skills" / "init-repo" / "resources" / "agy-verifier.template.md").exists(),
            "agy-verifier.template.md is retired; Antigravity uses the built-in research fallback",
        )

        path = ROOT / "agents" / "claude" / "verifier.md"
        self.assertTrue(path.is_file(), "Missing Claude/Cursor verifier profile: agents/claude/verifier.md")
        text = path.read_text(encoding="utf-8")
        self.assertTrue(text.startswith("---\n"))
        end_idx = text.find("\n---\n", 4)
        self.assertGreater(end_idx, 4)
        claude_fm = text[4:end_idx]
        claude_tools = re.findall(r"(?m)^\s*-\s*(\S+)\s*$", claude_fm.split("\ntools:\n", 1)[1])
        self.assertRegex(claude_fm, r"(?m)^name:\s*verifier\s*$")
        self.assertRegex(claude_fm, r"(?m)^readonly:\s*true\s*$")
        self.assertNotIn("subagent:", claude_fm)
        self.assertNotIn("mainAgent:", claude_fm)
        self.assertEqual(claude_tools, ["Read", "Grep", "Glob"])

        claude_manifest = json.loads((ROOT / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(claude_manifest.get("agents"), ["./agents/claude/verifier.md"])
        cursor_manifest = json.loads((ROOT / ".cursor-plugin" / "plugin.json").read_text(encoding="utf-8"))
        self.assertEqual(cursor_manifest.get("agents"), "./agents/claude/")


if __name__ == "__main__":
    unittest.main(verbosity=2)
