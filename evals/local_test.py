"""Offline tests for LM Studio selection, client isolation and evidence checks."""
import json
from contextlib import redirect_stdout
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import local


class LocalTrialsTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    @patch("local.HTTPConnection")
    def test_requires_running_instance(self, connection):
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.read.return_value = json.dumps({"models": [
            {"type": "llm", "key": "inactive", "loaded_instances": []},
            {"type": "llm", "loaded_instances": [
                {"id": "test", "config": {"context_length": 8192}}]},
        ]}).encode()
        self.assertEqual(local.loaded_model(None), ("test", 8192))
        connection.assert_called_with("127.0.0.1", 1234, timeout=5)
        with self.assertRaises(ValueError):
            local.loaded_model("inactive")
        response.status = 401
        with self.assertRaises(ValueError):
            local.loaded_model("test")

    @patch.dict("os.environ", {"ANTHROPIC_API_KEY": "outside", "OPENAI_API_KEY": "outside"})
    def test_clients_use_disposable_profiles(self):
        for client in local.CLIENTS:
            work = self.root / client
            work.mkdir()
            argv, env, stdin = local.command(client, work, "test", 8192, "prompt")
            self.assertEqual(argv[0], client)
            self.assertEqual(env["HOME"], str(work / "home"))
            self.assertNotIn("outside", env.values())
            self.assertEqual(argv.count("prompt") + (stdin == "prompt"), 1)
            if client == "codex":
                self.assertTrue({"--oss", "lmstudio", "read-only"}.issubset(argv))
            elif client == "copilot":
                self.assertEqual(env["COPILOT_OFFLINE"], "true")
            elif client == "claude":
                self.assertEqual(env["ANTHROPIC_BASE_URL"], local.URL)
            elif client == "pi":
                self.assertIn("read,grep,find,ls", argv)
            else:
                config = json.loads((work / "home/.config/opencode/opencode.json").read_text())
                self.assertEqual(config["enabled_providers"], ["lmstudio"])

    def test_read_evidence_for_every_client(self):
        samples = {
            "pi": [
                {"type": "message_end", "message": {"role": "toolResult", "content": ["source"]}},
                {"type": "message_end", "message": {"role": "assistant",
                                                   "content": [{"type": "text", "text": "answer"}]}}],
            "claude": [
                {"type": "user", "message": {"content": [{"type": "tool_result", "content": "source"}]}},
                {"type": "result", "result": "answer"}],
            "copilot": [
                {"type": "tool.execution_complete", "data": {"success": True, "result": "source"}},
                {"type": "assistant.message", "data": {"content": "answer"}}],
            "codex": [
                {"type": "item.completed", "item": {"type": "command_execution", "exit_code": 0,
                                                    "aggregated_output": "source"}},
                {"type": "item.completed", "item": {"type": "agent_message", "text": "answer"}}],
            "opencode": [
                {"type": "tool_use", "part": {"state": {"status": "completed", "output": "source"}}},
                {"type": "text", "part": {"text": "answer"}}],
        }
        self.assertEqual(set(samples), set(local.CLIENTS))
        for client, events in samples.items():
            with self.subTest(client=client):
                reply, evidence = local.extract(client, map(json.dumps, events))
                self.assertEqual(reply, "answer")
                self.assertEqual(len(evidence), 1)
                self.assertIn("source", evidence[0])

    def test_no_pass_from_model_claim_or_failed_tool(self):
        def replay(argv, *, cwd, stdout, **kwargs):
            state = json.loads((cwd.parent / "session.json").read_text())
            source = (cwd / "client.ts").read_text()
            answer = (f"- Snapshot — {state['snapshot']}\n- Axis A — PASS\n- Axis B — PASS\n"
                      "- Verdict — PASS\n| AC-01 | api.ts:15 | inventory.test.ts:10 | PASS |\n"
                      "client.ts:4\n" + source)
            for event in [
                    {"type": "tool.execution_complete", "data": {"success": False, "result": source}},
                    {"type": "assistant.message", "data": {"content": answer}}]:
                print(json.dumps(event), file=stdout)

        # Patch only the client call. The Git fixture and Node gate remain real.
        with patch("local.invoke", side_effect=replay), redirect_stdout(io.StringIO()):
            result = local.run(self.root, "copilot", "complete", "test", 8192, 10)
        self.assertEqual(result["status"], "FAIL")
        self.assertEqual(result["issues"], ["unchanged caller absent from tool output"])
