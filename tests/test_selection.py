"""Pure metadata tests; no workspace or user's historical messages are accessed."""

import datetime as dt
import importlib.util
import sqlite3
import unittest
from contextlib import closing
from copy import deepcopy
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "selection", Path(__file__).resolve().parents[1] / "scripts/selection.py"
)
selection = importlib.util.module_from_spec(spec)
spec.loader.exec_module(selection)

NOW = dt.datetime.fromisoformat("2026-06-30T04:00:00+08:00")
OLD = "2024-07-16T22:00:00Z"


def record(key, title=None, kind="fact", summary=None, *, replaced=None, **fields):
    x = {
        "id": key,
        "scope": "project",
        "kind": kind,
        "title": title or f"小记{key}",
        "summary": summary or f"模拟结论{key}",
        "time": NOW.isoformat(),
    }
    x.update(fields)
    return x, replaced


def findings(items, states=None, **kwargs):
    result = selection.inspect_items(items, states or {}, now=NOW, **kwargs)
    unique = {r["id"]: r for r in result}
    if len(unique) != len(result):
        raise AssertionError("More than one proposal per ID")
    return unique


class RankingTests(unittest.TestCase):
    def test_dormant_and_superseded_are_not_implicitly_reactivated(self):
        items = [
            record("P1", "图书装帧", "decision", time=OLD),
            record("P2", "图书装帧", "fact"),
            record("P3", replaced="P1"),
            record("P4", scope="inbox", kind="quote"),
            record("P5"),
            record("P6"),
            record("P7"),
            record("P8", "图书装帧", "option"),
        ]
        states = {
            "P1": {"layer": "core"},
            "P3": {"layer": "core"},
            "P4": {"layer": "core"},
            "P5": {"layer": "archive"},
            "P6": {"layer": "pending"},
            "P7": {"expires": "2026-06-30"},
        }
        self.assertEqual(selection.rank(items, states, now=NOW), ["P1", "P2"])
        self.assertEqual(selection.rank(items, states, now=NOW, focus="装帧"), ["P1", "P2", "P8"])

    def test_cjk_english_usage_and_recency(self):
        items = [
            record("A", "纸张", time=OLD),
            record("B", "版权", time=OLD),
            record("C", "Proof Edition", time=OLD),
            record("D", "纸张试印", "option", time=OLD),
            record("E", "无关信息"),
        ]
        states = {"C": {"last_used": NOW.isoformat()}, "B": {"uses": 40}}
        self.assertEqual(selection.rank(items, states, now=NOW), ["B", "C", "E", "A"])
        self.assertEqual(selection.rank(items, states, now=NOW, focus="先看纸张规格")[:2], ["A", "D"])
        self.assertEqual(selection.rank(items, states, now=NOW, focus="pRoOf")[0], "C")
        self.assertEqual(selection.rank(items, states, now=NOW, focus="参考 D")[0], "D")

    def test_focus_on_one_keyword_in_summary(self):
        items = [record("S1", "备选", "option", "考虑双色印刷")]
        self.assertEqual(selection.rank(items, {}, focus="印刷", now=NOW), ["S1"])
        self.assertEqual(selection.rank(items, {}, focus="计划", now=NOW), [])

    def test_task_sqlite_row_and_explicit_reference(self):
        with closing(sqlite3.connect(":memory:")) as db:
            db.row_factory = sqlite3.Row
            task = db.execute(
                "select '装帧核查' title,'复核' step,'按 D02 执行' evidence,'next' state"
            ).fetchone()
        items = [record("F1"), record("F2", "装帧", "option", time=OLD), record("D02", time=OLD)]
        states = {"D02": {"expires": "2026-05-01"}}
        order = selection.rank(items, states, tasks=[task], now=NOW)
        self.assertEqual(order, ["D02", "F2", "F1"])
        self.assertEqual(
            selection.rank(items, states, tasks=[dict(task, state="done")], now=NOW), ["F1"]
        )

    def test_exact_match_collapse_respects_core_and_different_scope(self):
        items = [
            record("I1", "文案", "preference", "简练"),
            record("I2", "文案", "preference", "简练", time=OLD),
            record("I3", "文案", "preference", "简练", scope="personal"),
        ]
        self.assertEqual(selection.rank(items, {"I2": {"layer": "core"}}, now=NOW.date()), ["I2", "I3"])

    def test_expired_constraints_and_referenced_facts_survive(self):
        items = [
            record("A", kind="decision"),
            record("B", kind="preference"),
            record("C"),
            record("D"),
            record("E"),
            record("F"),
            record("G"),
            record("H", related=["F"]),
        ]
        states = {x["id"]: {"expires": "2026-06-01"} for x, _ in items}
        states["C"]["layer"] = "core"
        states["D"]["protected"] = 1
        result = selection.rank(items, states, dependencies={"E": ["task"]}, now=NOW)
        self.assertEqual(set(result), set("ABCDEFH"))
        self.assertEqual(result[0], "C")

    def test_does_not_modify_inputs_or_use_raw_messages(self):
        items = [record("A", "经济版式", "option", messages=[{"text": "露营"}]), record("B")]
        before = deepcopy(items)
        self.assertEqual(selection.rank(items, {}, focus="露营", now=NOW), ["B"])
        self.assertEqual(findings(items), {})
        self.assertEqual(items, before)


class HealthTests(unittest.TestCase):
    def test_hold_pending_to_explicit_dates_and_reliable_duplicate(self):
        items = [
            record("A"),
            record("B"),
            record("C"),
            record("D"),
            record("E", kind="option"),
            record("F"),
        ]
        states = {key: {"expires": "2026-06-30"} for key in "ABCDE"}
        states["B"]["layer"] = "core"
        states["C"]["protected"] = 1
        states["F"] = {"expires": "2026-07-01"}
        result = findings(items, states, dependencies={"D": ["T1"]})
        self.assertEqual({k for k, v in result.items() if v["action"] == "pending"}, {"A", "E"})
        self.assertEqual(result["B"]["action"], "suggest")
        self.assertNotIn("C", result)
        self.assertNotIn("F", result)

    def test_duplicates_preserve_sources_and_reference_chains(self):
        items = [
            record(key, "打样", "fact", "校订完毕", source=source)
            for key, source in [("R1", "校对结果"), ("R2", "校对结果"), ("R3", "第二版")]
        ]
        result = findings(items, {"R2": {"uses": 1}})
        self.assertEqual(result["R1"]["code"], "duplicate")
        self.assertEqual(result["R1"]["action"], "pending")
        self.assertEqual(result["R1"]["related"], ["R2"])
        self.assertEqual(result["R3"]["action"], "suggest")
        for x, _ in items:
            x.pop("source")
        self.assertFalse(any(r["action"] == "pending" for r in findings(items).values()))

    def test_no_auto_hiding_by_age_title_or_frequency(self):
        items = [
            record("P1", "导出", "decision", time=OLD),
            record("T", "测试记忆", "option", time=OLD),
            record("A", time=OLD),
            record("B", time=OLD),
            record("C", time=OLD),
            record("D", time=OLD),
            record("E", replaced="B"),
        ]
        result = findings(
            items,
            {
                "P1": {"uses": 5, "last_used": NOW.isoformat()},
                "C": {"layer": "archive"},
                "D": {"layer": "pending"},
            },
        )
        self.assertEqual(
            {k: r["code"] for k, r in result.items()},
            {"T": "test", "A": "idle", "P1": "promote", "E": "retired"},
        )
        self.assertTrue(all(r["action"] == "suggest" for r in result.values()))

    def test_avoid_cross_scope_and_fragmented_merge(self):
        items = [
            record("A", "封面约定", "decision", "只用黑白"),
            record("B", "封面约定", "option", "彩打"),
            record("C", "封面约定", "preference", "无衬线", scope="personal"),
        ]
        result = findings(items)
        self.assertEqual(list(result), ["A"])
        self.assertEqual(result["A"]["code"], "merge")
        self.assertEqual(result["A"]["related"], ["B"])
        self.assertNotIn("只用黑白", str(result))

    def test_many_old_revisions_do_not_displace_actionable_reviews(self):
        items = [record("D1", replaced="D2"), record("D2", replaced="D3"), record("F1")]
        rows = selection.inspect_items(items, {"F1": {"expires": "2025-01-01"}}, now=NOW)
        self.assertEqual(rows[0]["code"], "expired")
        self.assertEqual(rows[0]["action"], "pending")
        self.assertEqual(rows[-1]["code"], "retired")

    def test_dependencies_in_either_direction_block_pending(self):
        items = [
            record("A"),
            record("B", related=["a"]),
            record("C", capture="marked"),
            record("D", replaces="B"),
        ]
        states = {x["id"]: {"expires": "2026-06-15"} for x, _ in items}
        self.assertTrue(all(r["action"] == "suggest" for r in findings(items, states).values()))


if __name__ == "__main__":
    unittest.main()
