"""One-time, workspace-bound cleanup proposals. The caller owns the SQLite transaction.

A preview is never authorization. The assistant must ask about this exact list
before invoking delete, and pass only the IDs the user explicitly approved.
"""

import datetime as dt
import hashlib
import json
import os
import re
import secrets
import time
from pathlib import Path

LIFETIME = 24 * 60 * 60
LIMIT = 20
TYPES = {
    "decision": "决定",
    "preference": "偏好",
    "fact": "事实",
    "option": "备选",
    "quote": "待整理原话",
}
LAYERS = {"core": "核心", "active": "活跃", "archive": "归档", "pending": "待清理"}


def ensure_schema(db):
    db.execute("""
        CREATE TABLE IF NOT EXISTS memory_reviews(
            token_hash TEXT PRIMARY KEY, created INTEGER NOT NULL,
            ids TEXT NOT NULL, fingerprint TEXT NOT NULL, erase INTEGER NOT NULL
        )
    """)


def add_commands(subs):
    group = subs.add_parser("review", help="预览清理批次、保留、归档、暂缓，或确认删除")
    actions = group.add_subparsers(dest="review_action", required=True)
    preview = actions.add_parser("preview", allow_abbrev=False, help="列出影响，暂不修改任何记忆")
    preview.add_argument("ids", nargs="+")
    preview.add_argument("--reason", help="本次建议清理的简短依据，不填时使用各条已有理由")
    preview.add_argument("--erase", action="store_true", help="仅明确要求单项擦除时可预览受保护项")
    for op, caption in (
        ("delete", "用户明确确认后删除指定项"),
        ("archive", "归档"),
        ("keep", "保留并保护"),
        ("cancel", "暂缓本次清理"),
    ):
        cmd = actions.add_parser(op, allow_abbrev=False, help=caption)
        cmd.add_argument("token", help="本次预览返回的一次性批次号")
        if op == "delete":
            cmd.add_argument(
                "--confirm",
                action="extend",
                nargs="+",
                required=True,
                help="逐个列出获准删除的准确编号",
            )
            cmd.add_argument("--erase", action="store_true", help="仅适用于单项擦除预览")
        elif op != "cancel":
            cmd.add_argument("--ids", action="extend", nargs="+", help="可选本批子集，默认处理全批")


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def _ids(keys, ident):
    _check(isinstance(keys, list) and 1 <= len(keys) <= LIMIT, f"每批请指定 1 到 {LIMIT} 条记录")
    checked = [ident(k) for k in keys]
    _check(len({k.casefold() for k in checked}) == len(checked), "同一批次不能重复指定编号")
    return checked


def _digest(value):
    return hashlib.sha256(value.encode("utf8")).hexdigest()


def _json(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _key(root, token):
    _check(re.fullmatch(r"R-[0-9a-f]{32}", token), "批次号格式不正确")
    return _digest(os.path.normcase(str(Path(root).resolve())) + "\0" + token)


def _snapshot(db, keys, erase, short, reason=None):
    """Bind the whole list, including items not selected in a later partial action."""
    import lifecycle

    states = lifecycle.states(db)
    refs = lifecycle.dependencies(db)
    rows = []
    lines = []
    for key in keys:
        row = db.execute(
            "SELECT id,body,sha,retired_by,captured FROM records WHERE id=?", (key,)
        ).fetchone()
        _check(row and row[0] == key and row[1], "编号不符、已删除或不存在，请重新核对 " + key)
        _, body, sha, retired_by, captured = row
        _check(_digest(body) == sha, "记录校验失败 " + key)
        record = json.loads(body)
        _check(isinstance(record, dict) and record.get("id") == key, "记录内部编号不符 " + key)
        state = dict(states.get(key, {}))
        layer = state.get("layer", "active")
        _check(layer in LAYERS, "记忆层级无效 " + key)
        dependencies = sorted(refs.get(key, ()))
        guards = []
        if layer == "core":
            guards.append("核心记忆")
        if state.get("protected"):
            guards.append("已要求保留")
        if dependencies:
            guards.append("、".join(dependencies))
        if retired_by and not any(x.startswith("更正 ") for x in dependencies):
            guards.append("已被 " + retired_by + " 取代")
        if record.get("replaces") and not any(x.startswith("旧版 ") for x in dependencies):
            guards.append("涉及更正链 " + record["replaces"])
        if guards and not erase:
            raise ValueError(
                f"{key} 受保护（{'，'.join(guards)}），整批未处理。"
                "保留该项或重新预览其他编号。只有用户明确要求单项擦除时才使用 preview 编号 --erase。"
            )
        rows.append([key, sha, retired_by, captured, state, dependencies])
        why = reason or state.get("reason") or "尚无明确清理依据，请先核实用途再决定"
        lines.append(
            f"{key}　{record['scope']}　{TYPES[record['kind']]}　{LAYERS[layer]}　"
            f"{record['time'][:10]}　{short(record['title'], 100)}\n"
            f"  理由　{short(why, 340)}　含 {len(record['messages'])} 则原话"
        )
        if guards:
            lines.append("  单项擦除会影响　" + "，".join(guards))
    return _digest(_json([erase, rows])), lines


def _preview(db, a, root, ident, short, now):
    keys = _ids(a.ids, ident)
    _check(not a.erase or len(keys) == 1, "单项擦除只能指定一条记录")
    reason = short(a.reason) if a.reason is not None else None
    fingerprint, lines = _snapshot(db, keys, a.erase, short, reason)
    token = "R-" + secrets.token_hex(16)
    # Even a subsequent cancellation must invalidate older, overlapping lists.
    # Keep disjoint proposals usable across concurrent project sessions.
    db.execute(
        """DELETE FROM memory_reviews WHERE created<=? OR EXISTS(
        SELECT 1 FROM json_each(memory_reviews.ids) AS old
        JOIN json_each(?) AS new ON old.value=new.value
    )""",
        (now - LIFETIME, _json(keys)),
    )
    db.execute(
        "INSERT INTO memory_reviews VALUES(?,?,?,?,?)",
        (_key(root, token), now, _json(keys), fingerprint, int(a.erase)),
    )
    deadline = dt.datetime.fromtimestamp(now + LIFETIME).astimezone().isoformat(timespec="seconds")
    mode = "单项擦除，确认时仍需 --erase" if a.erase else "可选择部分编号删除，也可归档、保留或暂缓"
    return "\n".join(
        [
            f"批次 {token}　有效至 {deadline}　一次有效",
            *lines,
            f"尚未更改记忆。{mode}。须先征得用户对具体编号的明确同意。",
            "删除会清除工作台中的该条原话、摘要和阅读副本，保留撤回编号，不恢复旧结论。",
            "不会清除客户端聊天、其他记录、任务、项目文件和备份。未选项保持原状。",
        ]
    ), []


def run(db, a, *, root, ident, short):
    """Return (message, deleted_ids). The caller handles reading copies and commit."""
    _check(db.in_transaction, "请在工作台写事务中执行清理")
    now = int(time.time())
    op = a.review_action
    if op == "preview":
        return _preview(db, a, root, ident, short, now)

    token_hash = _key(root, a.token)
    row = db.execute(
        "SELECT created,ids,fingerprint,erase FROM memory_reviews WHERE token_hash=?", (token_hash,)
    ).fetchone()
    _check(row, "批次不存在、已使用或工作区已变化。请重新预览。")
    created, raw, fingerprint, erase = row
    _check(type(created) is int and 0 <= now - created < LIFETIME, "批次已过期或时钟异常，请重新预览")
    if op == "cancel":
        db.execute("DELETE FROM memory_reviews WHERE token_hash=?", (token_hash,))
        return "已暂缓，批次已作废，未更改记忆。", []

    keys = _ids(json.loads(raw), ident)
    _check(
        erase == int(getattr(a, "erase", False)) and (not erase or len(keys) == 1),
        "请按原预览的操作范围确认，单项擦除须两次指定 --erase",
    )
    selected = _ids(a.confirm if op == "delete" else (a.ids or keys), ident)
    _check(set(selected) <= set(keys), "确认的编号不在本批或大小写不符，整批未处理。")
    current, _ = _snapshot(db, keys, bool(erase), short)
    _check(current == fingerprint, "批次内容、层级或关联已变化，请重新预览并确认。")
    if op == "delete":
        for key in selected:
            db.execute("UPDATE records SET body=NULL,sha=NULL WHERE id=?", (key,))
            db.execute("DELETE FROM memory_state WHERE id=?", (key,))
        caption = "已删除"
    else:
        import lifecycle

        _check(op in ("archive", "keep"), "不支持的清理操作")
        states = lifecycle.states(db)
        for key in selected:
            if op == "archive":
                lifecycle.set_layer(db, key, "archive", "用户选择归档")
            else:
                previous = states.get(key, {})
                expires = previous.get("expires")
                expired = expires and expires <= dt.date.today().isoformat()
                layer = "archive" if previous.get("layer") == "archive" or expired else "active"
                lifecycle.set_layer(db, key, layer, "用户确认保留", protected=True)
        caption = "已归档" if op == "archive" else "已保留并保护"
    db.execute("DELETE FROM memory_reviews WHERE token_hash=?", (token_hash,))
    return caption + "　" + "、".join(
        selected
    ) + "。批次已作废，未选项保持原状。", selected if op == "delete" else []
