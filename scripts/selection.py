"""Rank short metadata and suggest maintenance. Never read transcripts or write to the desk."""

import datetime as dt
import math
import re
from collections import defaultdict

IDLE_DAYS = 180
PROMOTE_USES = 5
_TEMPORARY = {"fact", "option"}
_WORDS = re.compile(r"[\u3400-\u9fff]+|[a-z0-9]+")
_IDENTIFIERS = re.compile(r"[a-z0-9][a-z0-9_-]*")
_COMMON = frozenset(
    {
        "the",
        "on",
        "of",
        "is",
        "and",
        "it",
        "to",
        "for",
        "at",
        "this",
        "how",
        "with",
        "we",
        "you",
        "project",
        "task",
        "please",
        "一个",
        "项目",
        "任务",
        "如何",
        "什么",
        "需要",
        "继续",
        "当前",
        "方案",
        "确认",
        "之前",
        "已经",
    }
)
_TEST = re.compile(
    r"测试留档|留档测试|记忆测试|测试记忆|教程演示|模拟留档|验证留档|"
    r"\b(?:test (?:archive|capture|memory)|tutorial demo)\b",
    re.IGNORECASE,
)


def _today(now):
    if now is None:
        return dt.date.today()
    if isinstance(now, dt.datetime):
        return now.date()
    return now


def _terms(text):
    """CJK character pairs plus whole words. Generic task language is weak evidence."""
    parts = set()
    for word in _WORDS.findall(text.casefold()):
        if word[0] >= "\u3400":
            parts.update(word[i : i + 2] for i in range(len(word) - 1))
        elif len(word) > 1 and not word.isdecimal():
            parts.add(word)
    return parts - _COMMON


def _context(tasks):
    terms, identifiers = set(), set()
    for task in tasks:
        fields = dict(task)
        if fields.get("state") == "done":
            continue
        text = " ".join(fields.get(k) or "" for k in ("title", "step", "evidence"))
        identifiers.update(_IDENTIFIERS.findall(text.casefold()))
        terms.update(_terms(text))
    return terms, identifiers


def _linked(items, dependencies):
    """Honor both directions of recorded references even when no external map is supplied."""
    linked = {k.casefold() for k, refs in (dependencies or {}).items() if refs}
    for x, retired in items:
        refs = [*x.get("related", ()), x.get("replaces"), retired]
        if any(refs):
            linked.add(x["id"].casefold())
            linked.update(v.casefold() for v in refs if v)
    return linked


def _allowed_pending(x, state, linked):
    # Neither an old timestamp nor a keyword qualifies a record for automatic hiding.
    return (
        x["kind"] in _TEMPORARY
        and state.get("layer", "active") == "active"
        and not state.get("protected")
        and x.get("capture") != "marked"
        and x["id"].casefold() not in linked
    )


def _expired(state, today):
    end = state.get("expires")
    return bool(end and dt.date.fromisoformat(end) <= today)


def _age(x, state, today):
    latest = dt.datetime.fromisoformat(x["time"]).date()
    if state.get("last_used"):
        latest = max(latest, dt.datetime.fromisoformat(state["last_used"]).date())
    return max(0, (today - latest).days)


def _signature(x):
    # Keep case, punctuation and internal whitespace. They can change a requirement.
    return (x["scope"], x["kind"], x["title"].strip(), x["summary"].strip())


def _match(terms, title, summary):
    return 2 * min(4, len(terms & title)) + min(4, len(terms & summary))


def rank(items, states, *, focus="", tasks=(), now=None, dependencies=None):
    """Return eligible IDs, strongest first. Caller controls the character budget."""
    items = list(items)
    today = _today(now)
    focus_terms = _terms(focus)
    explicit = set(_IDENTIFIERS.findall(focus.casefold()))
    task_terms, cited = _context(tasks)
    linked = _linked(items, dependencies) | cited
    scored = []
    for x, retired in items:
        key = x["id"]
        state = states.get(key, {})
        layer = state.get("layer", "active")
        if retired or layer not in {"core", "active"} or x["scope"] == "inbox" or x["kind"] == "quote":
            continue
        if _expired(state, today) and _allowed_pending(x, state, linked):
            continue
        core = layer == "core"
        direct = key.casefold() in explicit
        referenced = key.casefold() in cited
        title, summary = _terms(x["title"]), _terms(x["summary"])
        query = _match(focus_terms, title, summary)
        context = _match(task_terms, title, summary)
        single_term = len(focus_terms) == 1 and query > 0
        if x["kind"] == "option" and not (
            core or direct or referenced or query >= 2 or context >= 2 or single_term
        ):
            continue
        age = _age(x, state, today)
        # Bounded usage and recency keep popular records from overwhelming a new subject.
        usage = min(10, 2 * math.log2(1 + state.get("uses", 0)))
        score = (
            500 * direct
            + 32 * referenced
            + 12 * query
            + 5 * context
            + usage
            + 6 / (1 + age / 45)
            + 2 * (x["kind"] in {"decision", "preference"})
        )
        scored.append((core, score, x))
    scored.sort(key=lambda entry: entry[:2], reverse=True)
    order, seen = [], set()
    for _, _, x in scored:
        sig = _signature(x)
        if sig not in seen:
            order.append(x["id"])
            seen.add(sig)
    return order


def inspect_items(items, states, *, dependencies=None, now=None):
    """Propose at most one maintenance action per ID. Never infer user consent."""
    items = list(items)
    linked = _linked(items, dependencies)
    today = _today(now)
    findings = []
    duplicates = defaultdict(list)
    topics = defaultdict(list)

    def add(key, code, reason, related=(), pending=False):
        findings.append(
            {
                "id": key,
                "code": code,
                "reason": reason,
                "action": "pending" if pending else "suggest",
                "related": list(related),
            }
        )

    for x, retired in items:
        key = x["id"]
        state = states.get(key, {})
        if state.get("layer", "active") in {"pending", "archive"} or state.get("protected"):
            continue
        if retired:
            add(key, "retired", "已有后续更正。保留历史链供回溯。", [retired])
            continue
        if x["scope"] == "inbox" or x["kind"] == "quote":
            continue
        if _expired(state, today):
            auto = _allowed_pending(x, state, linked)
            reason = "已到期，请核对是否仍需保留。" if auto else "到期但有保护或关联，先核对影响。"
            add(key, "expired", reason, pending=auto)
            continue
        duplicates[_signature(x)].append(x)

    # Work with one representative per exact match. Never compare every pair of records.
    def priority(x):
        state = states.get(x["id"], {})
        return (
            not _allowed_pending(x, state, linked),
            state.get("layer") == "core",
            state.get("uses", 0),
            -_age(x, state, today),
        )

    for group in duplicates.values():
        chosen = max(group, key=priority)
        for other in group:
            if other is chosen or states.get(other["id"], {}).get("layer") == "core":
                continue
            state = states.get(other["id"], {})
            same_source = bool(other.get("source") and other["source"] == chosen.get("source"))
            auto = same_source and _allowed_pending(other, state, linked)
            reason = (
                "标题、摘要与依据相同，请核对重复项。"
                if same_source
                else "标题和摘要一致，保留原文并核对来源。"
            )
            add(other["id"], "duplicate", reason, [chosen["id"]], pending=auto)

        key = chosen["id"]
        state = states.get(key, {})
        if state.get("layer") == "core":
            continue
        age = _age(chosen, state, today)
        if (
            chosen["kind"] in {"decision", "preference"}
            and state.get("uses", 0) >= PROMOTE_USES
            and age < IDLE_DAYS
        ):
            add(key, "promote", "已多次实际复用，确认长期适用时可提升为核心。")
        elif chosen["kind"] in _TEMPORARY and _TEST.search(chosen["title"] + " " + chosen["summary"]):
            add(key, "test", "可能是演示或记忆验证记录，请核对是否包含真实项目内容。")
        elif chosen["kind"] in _TEMPORARY and age >= IDLE_DAYS and key.casefold() not in linked:
            add(key, "idle", "至少 180 天未记录复用，先复核时效和背景。")
        else:
            topic = chosen["title"].strip().casefold()
            if len(topic) >= 2:
                topics[chosen["scope"], topic].append(key)

    for keys in topics.values():
        if len(keys) > 1:
            add(keys[0], "merge", "同范围同标题有不同结论，先核对取舍，再考虑整合。", keys[1:11])
    # In a bounded health report, historical corrections must not displace actionable items.
    order = {"expired": 0, "duplicate": 1, "promote": 2, "merge": 3, "test": 4, "idle": 5, "retired": 6}
    findings.sort(key=lambda r: (r["action"] != "pending", order[r["code"]]))
    return findings
