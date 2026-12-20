#!/usr/bin/env python3
"""Static integrity & multi-harness invariant checks for the YADL package."""

import json
import pathlib
import re
import subprocess
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent

ALLOWED_AGY_PLUGIN_KEYS = {
    "name",
    "displayName",
    "version",
    "author",
    "repository",
    "homepage",
    "description",
    "logo",
    "suggestedPrompts",
    "disabled",
}

EXPECTED_SKILLS = {"init-repo", "quick", "spec", "ship"}
MD_LINK_RE = re.compile(r"\[[^\]]+\]\(([^)]+)\)")


def packaged_files():
    raw = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT, text=True,
    )
    return [ROOT / path for path in raw.split("\0") if path]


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
        for rel in (".claude-plugin/plugin.json", ".cursor-plugin/plugin.json", "package.json"):
            data = json.loads((ROOT / rel).read_text(encoding="utf-8"))
            self.assertEqual(
                data.get("version"),
                version,
                f"{rel} version {data.get('version')!r} drifted from plugin.json {version!r}",
            )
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

    def test_plugins_do_not_register_command_hooks(self):
        for host in (".claude-plugin", ".cursor-plugin"):
            manifest = json.loads((ROOT / host / "plugin.json").read_text(encoding="utf-8"))
            self.assertNotIn("hooks", manifest, host)
        for path in ("hooks.json", "hooks/hooks.json"):
            self.assertFalse((ROOT / path).exists(), path)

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

                body = text[end_idx + 5 :]
                for target in MD_LINK_RE.findall(body):
                    clean_target = target.split("#", 1)[0].strip()
                    if not clean_target or clean_target.startswith(
                        ("http://", "https://", "mailto:", "conversation://", "customization://")
                    ):
                        continue
                    resolved = (skill_dir / clean_target).resolve()
                    self.assertTrue(
                        resolved.is_relative_to(skill_dir),
                        f"Link {target!r} in {skill_name}/SKILL.md escapes skill directory (breaks npx skills add)",
                    )
                    self.assertTrue(
                        resolved.exists(),
                        f"Broken relative link {target!r} in {skill_name}/SKILL.md",
                    )

        init_text = (ROOT / "skills" / "init-repo" / "SKILL.md").read_text(encoding="utf-8")
        section_5 = init_text.split("## 5. ", 1)[1].split("\n## ", 1)[0]
        asset_subdirs = {
            child.name
            for name in ("quick", "spec", "ship")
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
