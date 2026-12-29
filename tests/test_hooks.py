"""Exercise the hooks with mock messages and an isolated temporary workspace."""

import importlib.util
import os
import sys
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

PROJECT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("workspace_hooks", PROJECT / "scripts/hooks.py")
hooks = importlib.util.module_from_spec(spec)
with patch.object(sys, "path", [str(PROJECT / "scripts"), *sys.path]):
    spec.loader.exec_module(hooks)


@unittest.skipUnless(sys.platform == "win32", "Windows DPAPI required")
class HookTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.enterContext(patch.object(hooks, "ROOT", self.root))
        self.save = Mock(side_effect=lambda obj: obj["id"])
        self.enterContext(patch.object(hooks.memory.desk, "save_record", self.save))
        self.enterContext(patch.object(hooks.memory.desk, "sensitive", lambda t: "TEST_SECRET" in t))
        self.pending = self.root / "memory/pending"

    def emit(self, name, **kwargs):
        event = {
            "hook_event_name": name,
            "session_id": "session-A",
            "turn_id": "t-1",
            "cwd": str(self.root),
            "transcript_path": None,
        }
        result = hooks.handle({**event, **kwargs})
        self.assertNotIn("decision", result)
        self.assertNotEqual(result.get("continue"), False)
        return result

    def submit(self, text="【留档】测试", **kwargs):
        return self.emit("UserPromptSubmit", prompt=text, **kwargs)

    def stop(self, reply="测试回复", **kwargs):
        return self.emit("Stop", last_assistant_message=reply, **kwargs)

    def test_steering_uses_only_relative_script_and_ticket(self):
        response = self.submit("应当仅在工作区内暂存的用户话语。")
        advice = response["hookSpecificOutput"]["additionalContext"]
        self.assertIn("scripts/auto_memory.py keep H-", advice)
        self.assertIn("project/personal", advice)
        self.assertNotIn(str(self.root), advice)
        self.assertNotIn("用户话语", advice)
        self.assertNotIn(str(PROJECT), hooks.BRIEF)
        self.stop()
        self.save.assert_not_called()

    def test_session_context_is_constant(self):
        self.submit("【留档】不应注入的内容")
        for source in ("startup", "resume", "clear", "fork", "compact"):
            out = self.emit("SessionStart", source=source)["hookSpecificOutput"]
            self.assertEqual(out["hookEventName"], "SessionStart")
            self.assertIn("scripts/desk.py brief", out["additionalContext"])
            self.assertNotIn("不应注入", str(out))
        self.assertEqual(self.emit("SessionStart", source="other"), {})

    def test_scope_and_prefix(self):
        for text in ("不留档", "内容中有【留档】", " 【留档】测试"):
            self.submit(text)
            self.stop()
        for text in ("【留档】", None):
            self.submit(text)
        for opts in (
            {"cwd": str(self.root.parent)},
            {"cwd": str(self.root / "..")},
            {"cwd": ""},
            {"turn_id": None},
            {"session_id": ""},
            {"agent_id": "sub"},
            {"agent_type": "worker"},
            {"is_subagent": True},
        ):
            self.submit(**opts)
        self.assertFalse(list(self.pending.glob("*")))
        self.assertEqual(self.stop(), {})
        self.save.assert_not_called()

    def test_capture_exact_pair_and_receipt_once(self):
        sub = self.root / "子目录"
        sub.mkdir()
        prompt = "【留档】  标题\n双行🎯\r\n  "
        reply = "  答案\n保留空格  "
        self.assertEqual(self.submit(prompt, cwd=str(sub)), {})
        self.assertEqual(self.stop(session_id="session-B"), {})
        self.assertEqual(self.stop(turn_id="t-2"), {})
        self.assertEqual(self.stop(agent_id="child"), {})
        self.save.assert_not_called()
        result = self.stop(reply)
        self.assertEqual(self.stop(reply), {})
        self.save.assert_called_once()
        obj = self.save.call_args.args[0]
        self.assertRegex(obj["id"], r"^H-[a-f0-9]{20}$")
        self.assertIn(obj["id"], result["systemMessage"])
        self.assertEqual((obj["thread"], obj["turn"]), ("session-A", "t-1"))
        self.assertEqual((obj["scope"], obj["kind"]), ("inbox", "quote"))
        self.assertEqual(
            obj["messages"], [{"role": "user", "text": prompt}, {"role": "assistant", "text": reply}]
        )
        self.assertRegex(obj["time"], r"[+-]\d\d:\d\d$")
        self.assertEqual(obj["title"], "主动留档 " + obj["time"][:10])
        self.assertFalse(list(self.pending.iterdir()))

    def test_interrupt_cleans_only_matching_turn(self):
        self.submit()
        self.submit(turn_id="t-2")
        self.emit("Interrupt")
        self.assertEqual(self.stop(), {})
        self.stop(turn_id="t-2")
        self.save.assert_called_once()
        self.assertEqual(self.save.call_args.args[0]["turn"], "t-2")

    def test_expire_after_day_leaves_unrelated_files(self):
        self.submit()
        saved = next(self.pending.iterdir())
        unrelated = self.pending / "other.json"
        unrelated.touch()
        old = time.time() - 86401
        for file in (saved, unrelated):
            os.utime(file, (old, old))
        self.emit("SessionStart", source="compact")
        self.assertFalse(saved.exists())
        self.assertTrue(unrelated.exists())
        self.stop()
        self.save.assert_not_called()

    def test_sensitive_data_and_missing_reply_are_not_saved(self):
        self.assertEqual(
            self.submit("【留档】TEST_SECRET")["systemMessage"], hooks.SECRET["systemMessage"]
        )
        self.stop()
        self.assertFalse(list(self.pending.glob("*")))
        self.submit()
        self.assertEqual(self.stop("TEST_SECRET"), hooks.SECRET)
        self.submit()
        self.assertEqual(self.stop(None), hooks.FAIL)
        self.assertFalse(list(self.pending.iterdir()))
        self.save.assert_not_called()

    def test_failure_never_reports_success_or_reveals_data(self):
        for exc in (ValueError("TEST_SECRET"), OSError("TEST_SECRET")):
            self.submit()
            self.save.side_effect = exc
            self.assertEqual(self.stop(), hooks.FAIL)
            self.assertNotIn("TEST_SECRET", str(hooks.FAIL))
            self.assertFalse(list(self.pending.iterdir()))
        self.submit()
        self.save.side_effect = None
        self.save.return_value = None
        self.assertEqual(self.stop(), hooks.FAIL)


if __name__ == "__main__":
    unittest.main()
