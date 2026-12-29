"""Exercise real local hooks only in fresh, disposable test directories."""

import json
import os
import re
import shutil
import sys
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

PROJECT = Path(__file__).resolve().parents[1]
with patch.object(sys, "path", [str(PROJECT / "scripts"), *sys.path]):
    import hooks
    import receipts

am = hooks.memory
EMPTY = dict.fromkeys(("start", "submit", "stop", "capture", "failure"), 0)


@unittest.skipUnless(sys.platform == "win32", "Real Windows current-user protection required")
class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve() / "活动方案"
        self.config = self.root / ".codex" / "hooks.json"
        self.config.parent.mkdir(parents=True)
        self.config.write_text('{"hooks":{}}', encoding="utf8")
        self.file = self.root / "memory" / "hook-receipts.json"
        self.thread = "session-secret-for-test"
        self.turn = "turn-secret-for-test"
        for module in (hooks, am, am.desk):
            self.enterContext(patch.object(module, "ROOT", self.root))
        self.enterContext(patch.object(am.Path, "cwd", return_value=self.root))
        self.enterContext(patch.dict(os.environ, {"CODEX_THREAD_ID": self.thread}))

    def event(self, name, **fields):
        event = {
            "hook_event_name": name,
            "session_id": self.thread,
            "turn_id": self.turn,
            "cwd": str(self.root),
        }
        return hooks.handle({**event, **fields})

    def submit(self, prompt="【留档】这是一条虚构的活动方案"):
        return self.event("UserPromptSubmit", prompt=prompt)

    def stop(self, reply="收到虚构方案。"):
        return self.event("Stop", last_assistant_message=reply)

    def snapshot(self):
        return receipts.snapshot(self.root)

    def test_milestones_are_independent_and_private(self):
        self.assertEqual(self.snapshot(), EMPTY)
        self.assertFalse(self.file.exists())
        event = self.event("SessionStart", source="startup")
        self.assertIn("scripts/doctor.py --startup", str(event))
        start = self.snapshot()
        self.assertGreater(start["start"], 0)
        self.assertEqual(start["submit"], 0)
        self.submit()
        self.assertGreater(self.snapshot()["submit"], 0)
        self.assertEqual(self.snapshot()["capture"], 0)
        result = self.stop()
        rid = re.search(r"H-[a-f0-9]{20}", str(result))[0]
        state = self.snapshot()
        self.assertGreater(state["stop"], 0)
        self.assertGreaterEqual(state["capture"], state["stop"])
        self.assertEqual(state["failure"], 0)
        raw = self.file.read_text(encoding="ascii")
        for private in (rid, self.thread, self.turn, str(self.root)):
            self.assertNotIn(private, raw)
        self.assertEqual(set(json.loads(raw)), set(EMPTY) | {"proof", "binding", "row"})
        self.stop()
        self.assertEqual(self.snapshot()["capture"], state["capture"])
        capture = StringIO()
        with patch.object(sys, "argv", ["desk", "review", "preview", rid]), redirect_stdout(capture):
            am.desk.main()
        batch = capture.getvalue().split()[1]
        with (
            patch.object(sys, "argv", ["desk", "review", "delete", batch, "--confirm", rid]),
            redirect_stdout(StringIO()),
        ):
            am.desk.main()
        self.assertEqual(self.snapshot()["capture"], 0)
        self.assertGreater(self.snapshot()["stop"], 0)

    def test_deliberate_selection_verifies_but_signal_does_not(self):
        self.submit("我们决定以后统一采用单页排版。")
        self.stop()
        self.assertEqual(self.snapshot()["capture"], 0)
        self.assertEqual(self.snapshot()["failure"], 0)
        self.turn = "t2"
        result = self.submit("显式选择后才确认回执。")
        token = re.search(r"H-[a-f0-9]{20}\.[a-f0-9]{16}", str(result))[0]
        with (
            patch.object(sys, "argv", ["auto", "keep", token, "project", "fact", "本次活动", "结论"]),
            redirect_stdout(StringIO()),
        ):
            am.main()
        self.stop()
        self.assertGreater(self.snapshot()["capture"], 0)
        with am.desk.connect(True) as db:
            db.execute("UPDATE records SET sha='broken'")
        self.assertEqual(self.snapshot()["capture"], 0)

    def test_disabled_or_stray_events_never_verify(self):
        self.event("SessionStart", source="startup", cwd=str(self.root.parent))
        self.event("UserPromptSubmit", agent_id="worker", prompt="【留档】子任务")
        self.event("UserPromptSubmit", prompt="")
        self.event("Stop", last_assistant_message="")
        self.assertEqual(self.snapshot(), EMPTY)
        self.submit("【不记】请不要记")
        self.stop()
        self.submit("【留档】密码=synthetic-only")
        self.stop()
        self.submit()
        self.stop("password=synthetic-only")
        self.submit()
        self.event("Interrupt")
        self.stop()
        self.submit()
        self.event("Stop", turn_id="foreign", last_assistant_message="错配")
        self.event("Interrupt")
        self.submit("随便聊天")
        self.stop()
        (self.root / "memory" / "auto.paused").touch()
        self.submit()
        self.stop()
        self.assertEqual(self.snapshot()["capture"], 0)
        self.assertEqual(self.snapshot()["failure"], 0)

    def test_only_expected_failure_is_flagged(self):
        self.submit()
        self.stop(None)
        self.assertGreater(self.snapshot()["failure"], 0)
        self.assertEqual(self.snapshot()["capture"], 0)
        self.turn = "t2"
        self.submit()
        with patch.object(am.desk, "save_record", side_effect=OSError("synthetic-only")):
            self.assertEqual(self.stop(), hooks.FAIL)
        self.assertEqual(self.snapshot()["capture"], 0)
        self.turn = "t3"
        self.submit()
        self.stop()
        self.assertGreater(self.snapshot()["capture"], self.snapshot()["failure"])

    def test_config_and_root_are_bound(self):
        self.submit()
        self.stop()
        self.assertGreater(self.snapshot()["capture"], 0)
        clone = self.root.parent / "测试副本"
        shutil.copytree(self.root, clone)
        self.assertEqual(receipts.snapshot(clone), EMPTY)
        changed = self.config.stat().st_mtime_ns + 5_000_000
        os.utime(self.config, ns=(changed, changed))
        self.assertEqual(self.snapshot(), EMPTY)
        self.turn = "another"
        self.submit()
        self.config.write_text("{}", encoding="utf8")
        self.stop()
        self.assertEqual(self.snapshot()["capture"], 0)
        self.assertEqual(self.snapshot()["submit"], 0)
        self.assertGreater(self.snapshot()["stop"], 0)
        self.config.unlink()
        self.assertEqual(self.snapshot(), EMPTY)

    def test_receipt_error_does_not_block_archiving(self):
        self.file.mkdir(parents=True)
        self.submit()
        self.assertIn("已留档", self.stop()["systemMessage"])
        self.assertEqual(self.snapshot(), EMPTY)
        with am.desk.connect() as db:
            self.assertEqual(len(am.desk.records(db)), 1)

    def test_receipt_requires_database_commit(self):
        self.submit()
        with patch.object(am.desk, "save_record", side_effect=lambda record: record["id"]):
            self.stop()
        self.assertEqual(self.snapshot()["capture"], 0)

    def test_corrupt_or_unsupported_receipts_never_verify(self):
        self.submit()
        self.stop()
        before = self.file.read_text(encoding="ascii")
        self.file.write_text("bad", encoding="ascii")
        self.assertEqual(self.snapshot(), EMPTY)
        data = json.loads(before)
        data["proof"] = "0" * 64
        self.file.write_text(json.dumps(data), encoding="ascii")
        self.assertEqual(self.snapshot()["capture"], 0)
        self.file.write_text(before, encoding="ascii")
        with am.desk.connect(True) as db:
            row = db.execute("SELECT body FROM records").fetchone()
            item = json.loads(row["body"])
            item["capture"] = "signal"
            raw = am.desk.canonical(item)
            db.execute("UPDATE records SET body=?,sha=?", (raw, am.desk.digest(raw)))
        self.assertEqual(self.snapshot()["capture"], 0)


if __name__ == "__main__":
    unittest.main()
