"""Review actions against synthetic records. No user workspace or files are opened."""

import argparse
import hashlib
import importlib.util
import json
import re
import sqlite3
import sys
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("memory_review", ROOT / "scripts/review.py")
review = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(review)


def short(value, n=280):
    if not value.strip() or len(value) > n:
        raise ValueError
    return value.strip()


with patch.object(sys, "path", [str(ROOT / "scripts"), *sys.path]):
    import lifecycle
    from lifecycle import set_layer, states


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.db = self.enterContext(closing(sqlite3.connect(":memory:")))
        self.db.row_factory = sqlite3.Row
        self.db.execute(
            "CREATE TABLE records(id TEXT PRIMARY KEY COLLATE NOCASE,body TEXT,sha TEXT,retired_by TEXT,captured TEXT)"
        )
        self.db.execute(
            "CREATE TABLE tasks(id TEXT PRIMARY KEY,title TEXT,state TEXT,step TEXT,evidence TEXT,version INTEGER)"
        )
        self.db.execute("BEGIN IMMEDIATE")
        lifecycle.ensure_schema(self.db)
        review.ensure_schema(self.db)
        self.assertTrue(self.db.in_transaction)
        self.db.commit()
        self.parser = argparse.ArgumentParser()
        review.add_commands(self.parser.add_subparsers(dest="op"))
        self.current = 1_750_000_000
        self.enterContext(patch.object(review.time, "time", side_effect=lambda: self.current))
        self.root = ROOT
        for key in ("A1", "A2", "A3"):
            self.seed(key)
        set_layer(self.db, "A2", "pending", "自动建议")
        self.db.commit()

    def seed(self, key, **changes):
        record = {
            "id": key,
            "scope": "project",
            "kind": "fact",
            "time": "2025-05-16T01:06:40Z",
            "title": "假想项目展示标题",
            "messages": [{"role": "user", "text": "原文不可见"}],
            "summary": "摘要不可见",
        }
        raw = json.dumps({**record, **changes}, ensure_ascii=False)
        digest = hashlib.sha256(raw.encode()).hexdigest()
        self.db.execute("INSERT OR REPLACE INTO records VALUES(?,?,?,NULL,'clock')", (key, raw, digest))

    def action(self, *args):
        parsed = self.parser.parse_args(["review", *args])
        with self.db:
            if not self.db.in_transaction:
                self.db.execute("BEGIN IMMEDIATE")
            return review.run(self.db, parsed, root=self.root, ident=str, short=short)

    def preview(self, *args):
        result, deleted = self.action("preview", *args)
        self.assertEqual(deleted, [])
        return re.search("R-[0-9a-f]{32}", result)[0]

    def live(self):
        return [
            r[0] for r in self.db.execute("SELECT id FROM records WHERE body IS NOT NULL ORDER BY id")
        ]

    def test_preview_does_not_copy_private_content_or_raw_token(self):
        msg, deleted = self.action("preview", "A1", "A2")
        self.assertFalse(deleted)
        for text in (
            "A1",
            "A2",
            "project",
            "事实",
            "2025-05-16",
            "假想项目展示标题",
            "尚无明确清理依据",
            "自动建议",
            "不会清除客户端",
        ):
            self.assertIn(text, msg)
        self.assertNotIn("原文不可见", msg)
        self.assertNotIn("摘要不可见", msg)
        token = self.preview("A2", "--reason", "仅作测试示范")
        stored = str([tuple(r) for r in self.db.execute("SELECT * FROM memory_reviews")])
        for text in (
            "原文不可见",
            "摘要不可见",
            "假想项目展示标题",
            "自动建议",
            "仅作测试示范",
            token,
            str(ROOT),
        ):
            self.assertNotIn(text, stored)
        self.assertEqual(self.live(), ["A1", "A2", "A3"])

    def test_partial_delete_tombstones_only_approved_id_and_consumes_batch(self):
        token = self.preview("A1", "A2")
        _, deleted = self.action("delete", token, "--confirm", "A2")
        self.assertEqual(deleted, ["A2"])
        self.assertEqual(self.live(), ["A1", "A3"])
        self.assertNotIn("A2", states(self.db))
        tombstone = self.db.execute("SELECT body,sha FROM records WHERE id='A2'").fetchone()
        self.assertEqual(tuple(tombstone), (None, None))
        with self.assertRaises(ValueError):
            self.action("delete", token, "--confirm", "A1")

    def test_case_duplicate_unknown_and_extra_ids_are_rejected(self):
        for ids in [("A1", "a1"), ("A1", "A1"), ("a2",), ("MISSING",)]:
            with self.assertRaises(ValueError):
                self.preview(*ids)
        token = self.preview("A1", "A2")
        for ids in [("A1", "a2"), ("A1", "A1"), ("A1", "--confirm", "A1"), ("A1", "A3")]:
            with self.assertRaises(ValueError):
                self.action("delete", token, "--confirm", *ids)
        self.assertEqual(self.live(), ["A1", "A2", "A3"])

    def test_cancel_is_a_noop_and_invalidates_preview(self):
        token = self.preview("A2")
        before = states(self.db)
        self.action("cancel", token)
        self.assertEqual(states(self.db), before)
        with self.assertRaises(ValueError):
            self.action("delete", token, "--confirm", "A2")
        self.assertEqual(self.live(), ["A1", "A2", "A3"])

    def test_forged_expired_or_wrong_workspace_rejected(self):
        token = self.preview("A1", "A2")
        self.root = ROOT / "other"
        with self.assertRaises(ValueError):
            self.action("delete", token, "--confirm", "A1")
        self.root = ROOT
        forged = token[:-1] + ("a" if token[-1] != "a" else "b")
        with self.assertRaises(ValueError):
            self.action("delete", forged, "--confirm", "A1")
        self.current += 24 * 3600
        with self.assertRaises(ValueError):
            self.action("delete", token, "--confirm", "A1")
        self.assertEqual(self.live(), ["A1", "A2", "A3"])

    def test_detects_record_change_even_outside_requested_subset(self):
        token = self.preview("A1", "A2")
        self.seed("A2", title="同批次另一项已更正")
        self.db.commit()
        with self.assertRaises(ValueError):
            self.action("delete", token, "--confirm", "A1")
        self.assertEqual(self.live(), ["A1", "A2", "A3"])

    def test_new_overlapping_preview_supersedes_old_even_after_cancel(self):
        first = self.preview("A1", "A2")
        disjoint = self.preview("A3")
        newer = self.preview("A1")
        self.action("cancel", newer)
        with self.assertRaises(ValueError):
            self.action("delete", first, "--confirm", "A2")
        self.action("archive", disjoint)
        self.assertEqual(states(self.db)["A3"]["layer"], "archive")
        self.assertEqual(self.live(), ["A1", "A2", "A3"])

    def test_aba_state_change_is_caught_even_when_new_label_matches(self):
        token = self.preview("A1", "A2")
        set_layer(self.db, "A2", "archive", "移至历史")
        set_layer(self.db, "A2", "pending", "自动建议")
        self.db.commit()
        with self.assertRaises(ValueError):
            self.action("delete", token, "--confirm", "A1")
        self.assertEqual(self.live(), ["A1", "A2", "A3"])

    def test_new_summary_link_protects_source_and_invalidates_batch(self):
        token = self.preview("A1")
        self.seed("A3", related=["a1"])
        self.db.commit()
        with self.assertRaises(ValueError):
            self.action("delete", token, "--confirm", "A1")
        self.assertEqual(self.live(), ["A1", "A2", "A3"])

    def test_protection_and_new_dependencies_reject_whole_batch(self):
        token = self.preview("A1", "A2")
        self.db.execute("INSERT INTO tasks VALUES('T1','摘要','next','复核','参考 A2',1)")
        self.db.commit()
        with self.assertRaises(ValueError):
            self.action("delete", token, "--confirm", "A1", "A2")
        self.db.execute("UPDATE tasks SET state='done'")
        self.db.commit()
        self.action("keep", self.preview("A1", "A2"), "--ids", "A2")
        kept = states(self.db)["A2"]
        self.assertEqual((kept["layer"], kept["protected"]), ("active", 1))
        for ids in (("A2",), ("A1", "A2")):
            with self.assertRaises(ValueError):
                self.preview(*ids)
        set_layer(self.db, "A3", "core", "关键约束")
        self.db.commit()
        with self.assertRaises(ValueError):
            self.preview("A1", "A3")

    def test_corrections_protect_both_sides(self):
        t = self.preview("A1", "A2")
        self.seed("A3", replaces="A2")
        self.db.execute("UPDATE records SET retired_by='A3' WHERE id='A2'")
        self.db.commit()
        with self.assertRaises(ValueError):
            self.action("delete", t, "--confirm", "A1")
        for key in ("A2", "A3"):
            with self.assertRaises(ValueError):
                self.preview(key)
        erase = self.preview("A3", "--erase")
        self.action("delete", erase, "--confirm", "A3", "--erase")
        row = self.db.execute("SELECT retired_by FROM records WHERE id='A2'").fetchone()
        self.assertEqual(row[0], "A3")

    def test_privacy_erasure_requires_matching_flags_and_unchanged_dependencies(self):
        self.db.execute("INSERT INTO tasks VALUES('T1','检查','next','复核','参考 A1',1)")
        self.db.commit()
        with self.assertRaises(ValueError):
            self.preview("A1", "A2", "--erase")
        token = self.preview("A1", "--erase")
        with self.assertRaises(ValueError):
            self.action("delete", token, "--confirm", "A1")
        self.db.execute("UPDATE tasks SET version=2")
        self.db.commit()
        with self.assertRaises(ValueError):
            self.action("delete", token, "--confirm", "A1", "--erase")
        normal = self.preview("A2")
        with self.assertRaises(ValueError):
            self.action("delete", normal, "--confirm", "A2", "--erase")
        self.assertEqual(self.live(), ["A1", "A2", "A3"])

    def test_corruption_or_missing_record_rejected_without_partial_delete(self):
        token = self.preview("A1", "A2")
        for value in ("{} ", None):
            self.db.execute("UPDATE records SET body=? WHERE id='A2'", (value,))
            self.db.commit()
            with self.assertRaises(ValueError):
                self.action("delete", token, "--confirm", "A1", "A2")
            self.assertIn("A1", self.live())


if __name__ == "__main__":
    unittest.main()
