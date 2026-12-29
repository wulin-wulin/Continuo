"""Exercise the local capture flow in fresh Windows processes with synthetic data."""

import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

THREAD = "synthetic-thread"
TOKEN = re.compile(r"H-[0-9a-f]{20}\.[0-9a-f]{16}")
SIGNAL = "我们决定以后统一采用单页排版方案。"
QUESTION = "请比较这两种导出格式的文件大小，并列出各自的限制。"


@unittest.skipUnless(sys.platform == "win32", "Windows DPAPI required")
class AutoFlowTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.scripts = self.root / "scripts"
        self.scripts.mkdir()
        source = Path(__file__).resolve().parents[1] / "scripts"
        for name in (
            "desk.py",
            "hooks.py",
            "stage_seal.py",
            "auto_memory.py",
            "taskboard.py",
            "lifecycle.py",
            "review.py",
            "selection.py",
            "receipts.py",
        ):
            shutil.copyfile(source / name, self.scripts / name)
        self.memory = self.root / "memory"

    def cli(self, script, *args, stdin=b"", thread=THREAD, reject=False):
        env = dict(os.environ, CODEX_THREAD_ID=thread)
        result = subprocess.run(
            [sys.executable, "-E", "-S", "-X", "utf8", "-B", self.scripts / script, *args],
            cwd=self.root,
            env=env,
            input=stdin,
            check=False,
            capture_output=True,
            timeout=15,
        )
        stderr = result.stderr.decode("utf-8", "replace")
        self.assertNotIn("Traceback", stderr)
        if reject:
            self.assertNotEqual(result.returncode, 0, "Invalid selection was accepted")
        else:
            self.assertEqual(result.returncode, 0, stderr)
            self.assertEqual(stderr, "")
        return result.stdout.decode("utf-8")

    def auto(self, *args, **kwargs):
        return self.cli("auto_memory.py", *args, **kwargs)

    def event(self, name, turn="turn-one", **fields):
        payload = {
            "hook_event_name": name,
            "cwd": str(self.root),
            "session_id": THREAD,
            "turn_id": turn,
            "transcript_path": None,
            "permission_mode": "default",
            "model": "test",
        }
        if name == "Stop":
            payload["stop_hook_active"] = False
        payload.update(fields)
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        response = json.loads(self.cli("hooks.py", stdin=raw, thread=payload["session_id"]))
        self.assertNotEqual(response.get("continue"), False)
        self.assertNotIn("decision", response)
        return response

    def submit(self, text, **kwargs):
        response = self.event("UserPromptSubmit", prompt=text, **kwargs)
        context = response["hookSpecificOutput"]["additionalContext"]
        self.assertNotIn(text, context)
        tokens = set(TOKEN.findall(context))
        self.assertEqual(len(tokens), 1, context)
        return tokens.pop()

    def stop(self, reply="这是本轮的最终答复。", **kwargs):
        return self.event("Stop", last_assistant_message=reply, **kwargs)

    def records(self):
        db = self.memory / "desk.sqlite3"
        if not db.exists():
            return []
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as conn:
            return [
                json.loads(row[0])
                for row in conn.execute(
                    "SELECT body FROM records WHERE body IS NOT NULL ORDER BY rowid"
                )
            ]

    def stored_bytes(self):
        return b"\n".join(f.read_bytes() for f in self.memory.rglob("*") if f.is_file())

    def test_ordinary_stop_checks_expiry_without_retaining_the_turn(self):
        self.cli(
            "desk.py",
            "note",
            "F1",
            "--kind",
            "fact",
            "--title",
            "临时报价",
            "--summary",
            "一次有效",
            "--source",
            "临时报价表",
        )
        self.cli("desk.py", "layer", "F1", "--expires", "2020-01-01", "--reason", "报价截止")
        with closing(sqlite3.connect(self.memory / "desk.sqlite3")) as db:
            db.execute("UPDATE memory_policy SET checked=0")
            db.commit()
        self.event("UserPromptSubmit", prompt="本轮不要记录我的笔记。", turn="private")
        self.stop(turn="private")
        self.assertIn("活跃", self.cli("desk.py", "layer", "F1"))
        self.submit(QUESTION)
        self.stop()
        self.assertIn("待清理", self.cli("desk.py", "layer", "F1"))
        self.assertEqual([r["id"] for r in self.records()], ["F1"])
        self.cli("desk.py", "verify")

    def test_steering_invalidates_selection_and_preserves_exact_messages(self):
        first = QUESTION + "\r\n  synthetic-source-7823  "
        second = "补充一下，只比较横版排版。\n请保留单位。"
        final = "  已完成横版比较。\nsynthetic-final-4712\t"
        old = self.submit(first)
        self.assertIn(b"dpapi-v1:", self.stored_bytes())
        self.assertNotIn(b"synthetic-source-7823", self.stored_bytes())
        self.auto("keep", old, "project", "decision", "过期标题", "过期摘要")
        token = self.submit(second)
        self.assertNotEqual(token, old)
        self.auto("keep", old, "project", "decision", "旧选择", "不应生效", reject=True)
        self.auto("keep", token, "project", "decision", "横版对比范围", "只对比横版排版。")
        self.assertEqual(self.records(), [])
        self.assertNotIn(b"synthetic-source-7823", self.stored_bytes())
        self.stop(final)
        self.stop("迟到的重复回调")
        (record,) = self.records()
        self.assertEqual((record["thread"], record["turn"]), (THREAD, "turn-one"))
        self.assertEqual(
            (record["capture"], record["scope"], record["kind"]), ("assistant", "project", "decision")
        )
        self.assertEqual((record["title"], record["summary"]), ("横版对比范围", "只对比横版排版。"))
        self.assertEqual(
            record["messages"],
            [
                {"role": "user", "text": first},
                {"role": "user", "text": second},
                {"role": "assistant", "text": final},
            ],
        )
        self.assertIn(record["id"], self.cli("desk.py", "find", "synthetic-final-4712"))
        brief = self.cli("desk.py", "brief")
        self.assertIn("横版对比范围", brief)
        self.assertNotIn("synthetic-source-7823", brief)
        self.assertNotIn("synthetic-final-4712", brief)
        self.cli("desk.py", "verify")

    def test_same_turn_separate_replies_survive_retries_and_respect_forget(self):
        pending = self.memory / "pending"
        first_reply = "已将排版设为单页。"
        second_reply = "  导出对比结果\r\n格式甲 8 KB，格式乙 14 KB。\t"
        token = self.submit(SIGNAL)
        self.auto("keep", token, "project", "decision", "排版方案选择", "统一采用单页排版。")
        self.stop(first_reply)
        (first,) = self.records()
        self.assertEqual(list(pending.iterdir()), [])

        def save_second(retry_submit=False):
            token = self.submit(QUESTION)
            self.auto("keep", token, "project", "fact", "文件大小实测", "本次测得 8 KB 和 14 KB。")
            if retry_submit:
                self.assertEqual(self.submit(QUESTION), token)
            self.stop(second_reply)
            self.assertEqual(list(pending.iterdir()), [])

        save_second()
        records = self.records()
        self.assertEqual(len(records), 2)
        self.assertEqual(records[0], first)
        second = records[1]
        self.assertNotEqual(first["id"], second["id"])
        brief = self.cli("desk.py", "brief")
        for record, kind, title, prompt, reply in (
            (first, "decision", "排版方案选择", SIGNAL, first_reply),
            (second, "fact", "文件大小实测", QUESTION, second_reply),
        ):
            self.assertEqual((record["thread"], record["turn"]), (THREAD, "turn-one"))
            self.assertEqual((record["kind"], record["title"]), (kind, title))
            self.assertEqual(
                record["messages"],
                [
                    {"role": "user", "text": prompt},
                    {"role": "assistant", "text": reply},
                ],
            )
            self.assertIn(record["id"], brief)
            self.assertIn(title, brief)
        self.cli("desk.py", "verify")

        self.stop(second_reply)
        self.assertEqual(self.records(), records)
        save_second(retry_submit=True)
        self.assertEqual(self.records(), records)
        batch = self.cli("desk.py", "review", "preview", second["id"]).split()[1]
        self.cli("desk.py", "review", "delete", batch, "--confirm", second["id"])
        save_second()
        self.assertEqual(self.records(), [first])
        self.assertNotIn(second["id"], self.cli("desk.py", "brief"))
        self.cli("desk.py", "verify")

    def test_opt_out_cancels_prior_keep_and_later_same_turn_requests(self):
        token = self.submit(QUESTION)
        self.auto("keep", token, "project", "decision", "待撤销", "仅作测试。")
        self.event("UserPromptSubmit", prompt="【不记】本轮全部不要保存。")
        self.event("UserPromptSubmit", prompt=SIGNAL)
        self.event("UserPromptSubmit", prompt="【留档】同一轮追加")
        self.stop()
        self.assertEqual(self.records(), [])

    def test_pause_still_allows_explicit_capture_and_resume_restores_flow(self):
        self.auto("pause")
        paused = self.auto("status")
        self.assertNotRegex(str(self.event("UserPromptSubmit", prompt=SIGNAL)), TOKEN)
        self.stop()
        self.assertEqual(self.records(), [])
        self.event("UserPromptSubmit", turn="marked", prompt="【留档】虚构测试内容")
        self.stop(turn="marked")
        (record,) = self.records()
        self.assertEqual(
            (record["capture"], record["kind"], record["scope"]), ("marked", "quote", "inbox")
        )
        self.auto("resume")
        self.assertNotEqual(self.auto("status"), paused)
        self.submit(QUESTION, turn="resumed")
        self.stop(turn="resumed")
        self.assertEqual(self.records(), [record])

    def test_pause_revokes_an_active_choice_even_after_resume(self):
        token = self.submit(SIGNAL)
        self.auto("keep", token, "personal", "preference", "版面偏好", "默认使用单页。")
        self.auto("pause")
        self.auto("resume")
        self.auto("skip", token, reject=True)
        self.stop()
        self.assertEqual(self.records(), [])
        self.assertEqual(list((self.memory / "pending").glob("*")), [])

    def test_status_does_not_claim_client_trust(self):
        self.assertIn("未配置项目 Hooks", self.auto("status"))
        config = self.root / ".codex"
        config.mkdir()
        (config / "hooks.json").write_text("{}", encoding="utf-8")
        self.assertIn("客户端核实", self.auto("status"))

    def test_foreign_session_and_wrong_turn_cannot_claim_pending_question(self):
        token = self.submit(QUESTION)
        self.auto(
            "keep",
            token,
            "project",
            "decision",
            "错配",
            "不能跨会话选择。",
            thread="other-thread",
            reject=True,
        )
        self.stop(session_id="other-thread")
        self.stop(turn="other-turn")
        self.auto("skip", token)
        self.stop()
        self.assertEqual(self.records(), [])

    def test_ordinary_question_is_discarded_and_skip_overrides_signal(self):
        self.submit(QUESTION)
        self.stop()
        self.assertEqual(self.records(), [])
        token = self.submit(SIGNAL, turn="skip")
        self.auto("skip", token)
        self.stop(turn="skip")
        self.assertEqual(self.records(), [])
        self.submit(SIGNAL, turn="fallback")
        self.stop(turn="fallback")
        (record,) = self.records()
        self.assertEqual(
            (record["capture"], record["scope"], record["kind"], record["turn"]),
            ("signal", "inbox", "quote", "fallback"),
        )
        self.assertIn(record["id"], self.cli("desk.py", "find", "单页排版方案"))
        self.assertNotIn(record["id"], self.cli("desk.py", "brief"))

    def test_sensitive_input_and_final_reply_cannot_be_saved(self):
        fake = "password=synthetic-credential-5793"
        response = self.event("UserPromptSubmit", prompt=SIGNAL + fake)
        self.assertNotIn(fake, str(response))
        self.assertNotRegex(str(response), TOKEN)
        self.stop()
        token = self.submit(QUESTION, turn="sensitive-reply")
        self.auto("keep", token, "project", "decision", "测试回复", "含敏感信息应当拒绝。")
        self.assertNotIn(fake, str(self.stop(fake, turn="sensitive-reply")))
        self.assertEqual(self.records(), [])
        self.assertNotIn(fake.encode(), self.stored_bytes())

    def test_interrupt_prevents_late_selection_and_stop(self):
        token = self.submit(SIGNAL)
        self.event("Interrupt")
        self.auto("keep", token, "project", "decision", "迟到选择", "不应生效。", reject=True)
        self.stop()
        self.assertEqual(self.records(), [])


if __name__ == "__main__":
    unittest.main()
