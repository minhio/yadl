"""Run packaged command lines with inert JSON. Never execute fixture contents."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
INIT = ROOT / "skills/init-repo"


def command(path):
    obj = json.loads(path.read_text(encoding="utf-8"))
    group = obj.get("hooks", obj.get("destructive-command-guard"))
    if "beforeShellExecution" in group:
        return group["beforeShellExecution"][0]["command"]
    return group["PreToolUse"][0]["hooks"][0]["command"]


class HostSmokeTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="YADL smoke ")
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.nested = self.root / "nested directory"
        self.nested.mkdir()
        subprocess.run(["git", "init", "-q"], cwd=self.root, check=True)
        self.agents = self.root / ".agents"
        shutil.copytree(INIT / "scripts", self.agents / "hooks")
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("CLAUDE", "CODEX_", "YADL_HARNESS"))}
        self.env.update(CLAUDE_PROJECT_DIR=str(self.root), CLAUDE_PLUGIN_ROOT=str(ROOT),
                        CURSOR_PLUGIN_ROOT=str(ROOT))

    def run_event(self, manifest, cwd, payload):
        result = subprocess.run(command(manifest), shell=True, input=json.dumps(payload),
                                text=True, cwd=cwd, env=self.env, capture_output=True,
                                timeout=10, check=False)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout or "{}")

    def test_antigravity_project_command(self):
        template = "agy-windows-hooks" if os.name == "nt" else "agy-hooks"
        manifest = INIT / "resources" / f"{template}.template.json"
        for cmd, expected in (("git status", None), ("git reset --hard", "force_ask"),
                              ("git push --force origin main", "deny")):
            payload = {"hookEventName": "PreToolUse", "toolCall": {
                "name": "run_command", "args": {"CommandLine": cmd}}}
            self.assertEqual(self.run_event(manifest, self.agents, payload).get("decision"), expected)
            if os.name != "nt":
                self.assertEqual(self.run_event(ROOT / "hooks.json", ROOT, payload).get("decision"), expected)

    @unittest.skipIf(os.name == "nt", "POSIX project and plugin commands")
    def test_nested_project_and_plugin_commands(self):
        base = {"hook_event_name": "PreToolUse", "tool_name": "Bash",
                "tool_input": {"command": "git reset --hard"}}
        codex = {**base, "turn_id": "example", "model": "codex"}
        for template, payload, expected in (
            (INIT / "resources/claude-settings.template.json", base, "ask"),
            (ROOT / "hooks/claude-hooks.json", base, "ask"),
            (ROOT / "hooks/claude-hooks.json", codex, "deny"),
            (INIT / "resources/codex-hooks.template.json", codex, "deny"),
        ):
            response = self.run_event(template, self.nested, payload)
            self.assertEqual(response["hookSpecificOutput"]["permissionDecision"], expected)
        for template in (INIT / "resources/cursor-hooks.template.json", ROOT / "hooks/cursor-hooks.json"):
            payload = {"hook_event_name": "beforeShellExecution", "command": "git reset --hard"}
            self.assertEqual(self.run_event(template, self.nested, payload)["permission"], "ask")


if __name__ == "__main__":
    unittest.main(verbosity=2)
