#!/usr/bin/env python3
"""End-to-end test suite for scripts/destructive-guard.sh across all 4 stdin protocols."""

import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import tomllib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
GUARD_SCRIPT = ROOT / "scripts" / "destructive-guard.sh"
FIXTURES_PATH = ROOT / "tests" / "guard_fixtures.json"


def run_guard(payload_str, args=None, env_overrides=None):
    cmd = [str(GUARD_SCRIPT)] + (args or [])
    env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE") and not k.startswith("CODEX_")}
    env.pop("YADL_HARNESS", None)
    if env_overrides:
        env.update(env_overrides)
    proc = subprocess.run(
        cmd,
        input=payload_str,
        text=True,
        capture_output=True,
        env=env,
        check=False,
    )
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


class DestructiveGuardShellTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixtures = json.loads(FIXTURES_PATH.read_text())

    def test_all_fixtures_antigravity_protocol(self):
        for item in self.fixtures:
            cmd = item["command"]
            expected = item["expected"]
            payload = json.dumps(
                {
                    "hookEventName": "PreToolUse",
                    "toolCall": {"id": "tc_1", "name": "run_command", "args": {"CommandLine": cmd}},
                }
            )
            code, out, err = run_guard(payload)
            self.assertEqual(code, 0, f"agy exit code != 0 for {cmd!r}: {err}")
            if expected == "allow":
                self.assertIn(out, ("", "{}"), f"agy allow should emit nothing or {{}}, got {out!r} for {cmd!r}")
            elif expected == "ask":
                parsed = json.loads(out)
                self.assertEqual(parsed.get("decision"), "force_ask", f"agy expected force_ask for {cmd!r}, got {parsed}")
                self.assertTrue(parsed.get("reason"))
            elif expected == "deny":
                parsed = json.loads(out)
                self.assertEqual(parsed.get("decision"), "deny", f"agy expected deny for {cmd!r}, got {parsed}")
                self.assertTrue(parsed.get("reason"))

    def test_all_fixtures_claude_protocol(self):
        for item in self.fixtures:
            cmd = item["command"]
            expected = item["expected"]
            payload = json.dumps(
                {
                    "hook_event_name": "PreToolUse",
                    "tool_name": "Bash",
                    "tool_input": {"command": cmd},
                }
            )
            code, out, err = run_guard(payload)
            self.assertEqual(code, 0, f"claude exit code != 0 for {cmd!r}: {err}")
            if expected == "allow":
                self.assertIn(out, ("", "{}"), f"claude allow should emit nothing or {{}}, got {out!r} for {cmd!r}")
            else:
                parsed = json.loads(out)
                hso = parsed.get("hookSpecificOutput") or {}
                self.assertEqual(hso.get("hookEventName"), "PreToolUse")
                self.assertEqual(
                    hso.get("permissionDecision"),
                    expected,
                    f"claude expected {expected} for {cmd!r}, got {parsed}",
                )
                self.assertTrue(hso.get("permissionDecisionReason"))

    def test_all_fixtures_codex_protocol(self):
        for item in self.fixtures:
            cmd = item["command"]
            expected = item["expected"]
            # Test auto-detection via Codex PreToolUseRequest fields (model + turn_id)
            payload = json.dumps(
                {
                    "hook_event_name": "PreToolUse",
                    "model": "gpt-5-codex",
                    "turn_id": "turn_01",
                    "tool_name": "Bash",
                    "tool_input": {"command": cmd},
                }
            )
            code, out, err = run_guard(payload)
            self.assertEqual(code, 0, f"codex exit code != 0 for {cmd!r}: {err}")
            if expected == "allow":
                self.assertIn(out, ("", "{}"), f"codex allow should emit nothing or {{}}, got {out!r} for {cmd!r}")
            else:
                parsed = json.loads(out)
                hso = parsed.get("hookSpecificOutput") or {}
                self.assertEqual(hso.get("hookEventName"), "PreToolUse")
                # Codex never accepts "ask" — both "ask" and "deny" must emit "deny" with a non-empty reason
                self.assertEqual(
                    hso.get("permissionDecision"),
                    "deny",
                    f"codex must never emit 'ask'; expected deny for {cmd!r}, got {parsed}",
                )
                reason = hso.get("permissionDecisionReason") or ""
                self.assertTrue(len(reason) > 0)
                if expected == "ask":
                    self.assertIn("Ask the user", reason)

    def test_codex_explicit_harness_flag(self):
        payload = json.dumps(
            {
                "hook_event_name": "PreToolUse",
                "tool_name": "Bash",
                "tool_input": {"command": "git reset --hard"},
            }
        )
        code, out, _ = run_guard(payload, args=["--harness", "codex"])
        self.assertEqual(code, 0)
        hso = json.loads(out)["hookSpecificOutput"]
        self.assertEqual(hso["permissionDecision"], "deny")
        self.assertIn("Ask the user", hso["permissionDecisionReason"])

    def test_all_fixtures_cursor_before_shell_execution_protocol(self):
        for item in self.fixtures:
            cmd = item["command"]
            expected = item["expected"]
            payload = json.dumps(
                {
                    "hook_event_name": "beforeShellExecution",
                    "conversation_id": "conv_1",
                    "generation_id": "gen_1",
                    "command": cmd,
                    "cwd": "/tmp",
                    "workspace_roots": ["/tmp"],
                }
            )
            code, out, err = run_guard(payload)
            self.assertEqual(code, 0, f"cursor exit code != 0 for {cmd!r}: {err}")
            if expected == "allow":
                self.assertIn(out, ("", "{}"), f"cursor allow should emit nothing or {{}}, got {out!r} for {cmd!r}")
            else:
                parsed = json.loads(out)
                self.assertEqual(
                    parsed.get("permission"),
                    expected,
                    f"cursor expected {expected} for {cmd!r}, got {parsed}",
                )
                self.assertTrue(parsed.get("user_message"))
                self.assertTrue(parsed.get("agent_message"))

    def test_malformed_and_non_string_inputs(self):
        malformed_cases = [
            "",
            "not valid json {",
            "[]",
            '["rm -rf /"]',
            '"rm -rf /"',
            "123",
            "null",
            json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": "not-a-dict"}),
            json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": 12345}}),
            json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": {"bad": 1}}}),
            json.dumps({"toolCall": ["not-a-dict"]}),
        ]
        for raw in malformed_cases:
            code, _, err = run_guard(raw)
            self.assertEqual(code, 0, f"Malformed payload crashed guard: {raw!r} stderr={err!r}")

        # List command coercion must still catch destructive argv lists
        list_cmd_payload = json.dumps(
            {
                "hook_event_name": "PreToolUse",
                "tool_name": "Bash",
                "tool_input": {"command": ["rm", "-rf", "/"]},
            }
        )
        code, out, _ = run_guard(list_cmd_payload)
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_missing_python3_warns_on_stderr(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            cat_bin = shutil.which("cat") or "/bin/cat"
            os.symlink(cat_bin, os.path.join(tmpdir, "cat"))
            proc = subprocess.run(
                ["/bin/sh", str(GUARD_SCRIPT)],
                input='{"hook_event_name":"beforeShellExecution","command":"echo hi"}',
                text=True,
                capture_output=True,
                env={"PATH": tmpdir},
                check=False,
            )
        self.assertEqual(proc.returncode, 0)
        self.assertIn("python3", proc.stderr)
        self.assertIn("[yadl]", proc.stderr)

    def test_verifier_subagent_readonly_enforcement(self):
        # Write/Edit tools inside verifier must be hard-denied on Claude Code
        for write_tool in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
            payload = json.dumps(
                {
                    "hook_event_name": "PreToolUse",
                    "agent_type": "yadl:verifier",
                    "tool_name": write_tool,
                    "tool_input": {"file_path": "src/app.ts"},
                }
            )
            code, out, _ = run_guard(payload)
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(out)["hookSpecificOutput"]["permissionDecision"], "deny")

        # Codex PreToolUse inside verifier role must hard-deny apply_patch (and Write/Edit aliases)
        for codex_write_tool in ("apply_patch", "Write", "Edit"):
            payload = json.dumps(
                {
                    "hook_event_name": "PreToolUse",
                    "model": "gpt-5-codex",
                    "turn_id": "turn_v1",
                    "agent_type": "verifier",
                    "tool_name": codex_write_tool,
                    "tool_input": {"patch": "*** Begin Patch"},
                }
            )
            code, out, _ = run_guard(payload, args=["--harness", "codex"])
            self.assertEqual(code, 0)
            self.assertEqual(
                json.loads(out)["hookSpecificOutput"]["permissionDecision"],
                "deny",
                f"Expected Codex verifier deny for {codex_write_tool!r}",
            )

        # Mutating Bash (including command-substitution, comment-quote, git -c, and git branch attacks) inside verifier must be hard-denied
        for bad_bash in (
            "echo pwn > src/app.ts",
            "rm src/app.ts",
            "git commit -m x",
            "python3 -c 'open(\"a\",\"w\")'",
            "git diff $(rm src/app.ts)",
            "git diff `rm src/app.ts`",
            'git diff "`rm src/app.ts`"',
            'git diff "$(echo pwn > src/app.ts)"',
            "git status # check what's modified\nrm -rf src/\necho pwn > src/app.ts",
            "git branch new-branch-mutation",
            "git branch -f main HEAD~1",
            "git branch -df some-branch",
            'git -c core.fsmonitor="rm -rf src" status',
            'git --exec-path=/tmp status',
        ):
            payload = json.dumps(
                {
                    "hook_event_name": "PreToolUse",
                    "agent_type": "verifier",
                    "tool_name": "Bash",
                    "tool_input": {"command": bad_bash},
                }
            )
            code, out, _ = run_guard(payload)
            self.assertEqual(code, 0)
            self.assertEqual(
                json.loads(out)["hookSpecificOutput"]["permissionDecision"],
                "deny",
                f"Expected verifier Bash deny for {bad_bash!r}",
            )

        # Read-only git/search Bash (including safe $(git merge-base ...) and SQL-keyword rg) must be allowed
        for safe_bash in (
            "git diff main...HEAD",
            "git diff $(git merge-base main HEAD)...HEAD",
            "git status",
            "git log -n 5",
            "git branch --show-current",
            "git branch -a",
            "git branch --list 'feat/*'",
            "rg BillingService src",
            "rg 'DROP TABLE' src/",
        ):
            payload = json.dumps(
                {
                    "hook_event_name": "PreToolUse",
                    "agent_type": "yadl:verifier",
                    "tool_name": "Bash",
                    "tool_input": {"command": safe_bash},
                }
            )
            code, out, _ = run_guard(payload)
            self.assertEqual(code, 0)
            self.assertEqual(out, "", f"Expected verifier Bash allow for {safe_bash!r}, got {out!r}")

    def test_verifier_frontmatter_and_codex_schema(self):
        verifier_md = (ROOT / "agents" / "verifier.md").read_text()
        for required_tool in ("read_file", "grep_search", "find_by_name", "list_dir", "Read", "Grep", "Glob"):
            self.assertIn(f"- {required_tool}", verifier_md)

        codex_hooks = json.loads((ROOT / "skills" / "init-repo" / "resources" / "codex-hooks.template.json").read_text())
        self.assertEqual(codex_hooks["hooks"]["PreToolUse"][0]["matcher"], "Bash|Write|Edit")

        toml_path = ROOT / "skills" / "init-repo" / "resources" / "codex-verifier.template.toml"
        parsed = tomllib.loads(toml_path.read_text())
        self.assertEqual(parsed.get("name"), "verifier")
        self.assertIsInstance(parsed.get("description"), str)
        self.assertIsInstance(parsed.get("developer_instructions"), str)
        features = parsed.get("features")
        self.assertIsInstance(features, dict)
        for k, v in features.items():
            self.assertIsInstance(v, bool, f"[features].{k} must be bool, got {type(v).__name__}")
        self.assertIs(features.get("shell_tool"), False)

    def test_expanded_runtime_home_protection(self):
        bindir = tempfile.TemporaryDirectory()
        self.addCleanup(bindir.cleanup)
        # Changing HOME can break version-manager shims before the guard runs.
        pathlib.Path(bindir.name, "python3").symlink_to(sys.executable)
        test_path = bindir.name + os.pathsep + os.environ["PATH"]
        fake_home = "/Users/yadl_test_home"
        for target, expected in (
            (fake_home, "deny"),
            (f"{fake_home}/", "deny"),
            (f"{fake_home}/*", "deny"),
            (f"{fake_home}/.", "deny"),
            (f"{fake_home}/workspace/dist", "allow"),
        ):
            payload = json.dumps(
                {
                    "hook_event_name": "PreToolUse",
                    "tool_name": "Bash",
                    "tool_input": {"command": f"rm -rf {target}"},
                }
            )
            code, out, err = run_guard(payload, env_overrides={"HOME": fake_home, "PATH": test_path})
            self.assertEqual(code, 0, err)
            if expected == "deny":
                self.assertEqual(json.loads(out)["hookSpecificOutput"]["permissionDecision"], "deny")
            else:
                self.assertEqual(out, "")


if __name__ == "__main__":
    unittest.main(verbosity=2)
