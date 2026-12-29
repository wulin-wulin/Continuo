"""Run the real hook and desk CLIs in a disposable workspace with synthetic input."""

import json
import shutil
import sqlite3
import subprocess
import sys
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory


@unittest.skipUnless(sys.platform == "win32", "Windows DPAPI required")
class DeskIntegrationTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.scripts = self.root / "scripts"
        self.scripts.mkdir()
        source = Path(__file__).resolve().parents[1] / "scripts"
        for script in (
            "hooks.py",
            "desk.py",
            "auto_memory.py",
            "stage_seal.py",
            "taskboard.py",
            "lifecycle.py",
            "review.py",
            "selection.py",
            "receipts.py",
        ):
            shutil.copyfile(source / script, self.scripts / script)
        self.memory = self.root / "memory"
        self.db = self.memory / "desk.sqlite3"
        self.pending = self.memory / "pending"

    def cli(self, script, *args, stdin=b""):
        result = subprocess.run(
            [sys.executable, "-E", "-S", "-X", "utf8", "-B", self.scripts / script, *args],
            cwd=self.root,
            input=stdin,
            check=False,
            capture_output=True,
            timeout=15,
        )
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        self.assertEqual(result.stderr, b"")
        return result.stdout.decode("utf-8")

    def event(self, name, **fields):
        payload = {
            "hook_event_name": name,
            "cwd": str(self.root),
            "session_id": "test-thread",
            "transcript_path": None,
            "permission_mode": "default",
            "model": "test",
        }
        if name != "SessionStart":
            payload["turn_id"] = "test-turn"
        if name == "Stop":
            payload["stop_hook_active"] = False
        payload.update(fields)
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        output = json.loads(self.cli("hooks.py", stdin=raw))
        self.assertNotEqual(output.get("continue"), False)
        self.assertNotIn("decision", output)
        return output

    def records(self):
        if not self.db.exists():
            return []
        with closing(sqlite3.connect(self.db.as_uri() + "?mode=ro", uri=True)) as conn:
            return [json.loads(row[0]) for row in conn.execute("SELECT body FROM records")]

    def assert_no_archive(self):
        self.assertEqual(self.records(), [])
        self.assertEqual([f for f in self.memory.rglob("*") if f.is_file()], [])

    def test_marked_pair_round_trip_and_compaction(self):
        prompt = "【留档】  集成测试用户标记✍️\r\n保留换行和末尾空格  "
        reply = "  集成测试助理标记\n~~~~\n第二行 \t"
        initial = self.event("SessionStart", source="startup")
        self.assertIn("scripts/desk.py brief", initial["hookSpecificOutput"]["additionalContext"])
        self.assertEqual(self.event("UserPromptSubmit", prompt=prompt), {})
        self.assertEqual(len(list(self.pending.glob("*.json"))), 1)
        self.assertEqual(self.records(), [])
        self.assertEqual(self.event("SessionStart", source="compact"), initial)
        receipt = self.event("Stop", last_assistant_message=reply)
        self.assertEqual(list(self.pending.iterdir()), [])
        (record,) = self.records()
        self.assertRegex(record["id"], r"^H-[0-9a-f]{20}$")
        self.assertIn(record["id"], receipt["systemMessage"])
        self.assertEqual((record["thread"], record["turn"]), ("test-thread", "test-turn"))
        self.assertEqual((record["scope"], record["kind"]), ("inbox", "quote"))
        self.assertEqual(
            record["messages"],
            [
                {"role": "user", "text": prompt},
                {"role": "assistant", "text": reply},
            ],
        )
        self.assertIn(record["id"], self.cli("desk.py", "find", "助理标记"))
        for role, included, excluded in (
            ("user", "用户标记", "助理标记"),
            ("assistant", "助理标记", "用户标记"),
        ):
            view = self.cli("desk.py", "show", record["id"], "--role", role)
            self.assertIn(included, view)
            self.assertNotIn(excluded, view)
        self.cli("desk.py", "verify")
        self.assertEqual(self.event("SessionStart", source="resume"), initial)
        brief = self.cli("desk.py", "brief")
        self.assertNotIn("用户标记", brief)
        self.assertNotIn("助理标记", brief)

    def test_unmarked_and_mid_message_marker_are_ignored(self):
        for text in ("普通对话", "仅说明【留档】用法"):
            response = self.event("UserPromptSubmit", prompt=text)
            self.assertIn("additionalContext", response["hookSpecificOutput"])
            self.assertEqual(self.records(), [])
            self.assertEqual(self.event("Stop", last_assistant_message="普通回复"), {})
            self.assert_no_archive()

    def test_sensitive_prompt_or_response_is_discarded(self):
        fake = "password=synthetic-unit-test-only"
        result = self.event("UserPromptSubmit", prompt="【留档】" + fake)
        self.assertNotIn(fake, str(result))
        self.assertEqual(self.records(), [])
        self.event("Stop", last_assistant_message="结束已屏蔽的轮次")
        self.assert_no_archive()
        self.assertEqual(self.event("Stop", last_assistant_message="普通回复"), {})
        self.event("UserPromptSubmit", turn_id="turn-2", prompt="【留档】普通请求")
        result = self.event("Stop", turn_id="turn-2", last_assistant_message=fake)
        self.assertNotIn(fake, str(result))
        self.assertNotIn("已留档", str(result))
        self.assert_no_archive()

    def test_interrupt_erases_pending_pair_and_late_stop_is_ignored(self):
        self.event("UserPromptSubmit", prompt="【留档】中断测试")
        self.assertEqual(len(list(self.pending.glob("*.json"))), 1)
        self.assertEqual(self.event("Interrupt"), {})
        self.assert_no_archive()
        self.assertEqual(self.event("Stop", last_assistant_message="迟到的回复"), {})
        self.assert_no_archive()

    def test_same_turn_is_not_duplicated_or_overwritten(self):
        self.event("UserPromptSubmit", prompt="【留档】原始请求")
        for mismatch in ({"session_id": "other-thread"}, {"turn_id": "other-turn"}):
            self.assertEqual(self.event("Stop", last_assistant_message="错配", **mismatch), {})
        self.assertEqual(self.records(), [])
        self.event("Stop", last_assistant_message="原始回复")
        (original,) = self.records()
        self.assertEqual(self.event("Stop", last_assistant_message="重复回调"), {})
        # Replay the same user input. A different input after Stop is a new exchange.
        self.event("UserPromptSubmit", prompt="【留档】原始请求")
        result = self.event("Stop", last_assistant_message="尝试覆盖")
        self.assertNotIn("已留档", str(result))
        self.assertEqual(self.records(), [original])
        self.assertEqual(len(list((self.memory / "records").glob("*.md"))), 1)
        self.event("UserPromptSubmit", prompt="【留档】下一条不同的消息")
        result = self.event("Stop", last_assistant_message="第二段回复")
        self.assertIn("已留档", str(result))
        self.assertEqual(self.records()[0], original)
        self.assertEqual(len(self.records()), 2)
        self.assertEqual(self.records()[1]["messages"][-1]["text"], "第二段回复")
        self.assertEqual(list(self.pending.iterdir()), [])
        self.cli("desk.py", "verify")


if __name__ == "__main__":
    unittest.main()
