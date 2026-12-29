"""Local project desk. Only user-visible messages explicitly selected for retention."""

import argparse
import contextlib
import datetime as dt
import hashlib
import html
import json
import os
import re
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

import lifecycle
import review
import selection
import taskboard
from taskboard import STATES, taskrows

ROOT = Path(__file__).resolve().parent.parent
KEY = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,58}")
SCOPES = ("project", "personal")
KINDS = {
    "decision": "已定",
    "preference": "偏好",
    "fact": "当时观测",
    "option": "讨论备选",
    "quote": "原文待整理",
}
CAPTURE = {"assistant": "助理判断", "signal": "线索兜底", "marked": "主动标记"}
RISK = re.compile(
    r'(?i)(?:R-[0-9a-f]{32}(?![0-9a-f])|-----BEGIN (?:[\w ]+ )?PRIVATE KEY|(?:gh[pousr]_|github_pat_|sk-|AKIA)[a-z0-9_-]{14,}|(?:authorization\s*[:=]\s*|bearer\s+)[\w+./=_-]{8,}|(?:api[_-]?key|password|passwd|client_secret|access_token|refresh_token|cookie|密码|口令|私钥|密钥)[\s"\x27]*[:=：]\s*\S+|(?:https?|ssh)://[^/\s@]+:[^/\s@]+@)'
)


def sensitive(text):
    return bool(RISK.search(text))


def check(cond, reason):
    if not cond:
        raise ValueError(reason)


def now():
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def ident(v):
    check(
        isinstance(v, str)
        and KEY.fullmatch(v)
        and not re.fullmatch(r"(?i)con|aux|nul|prn|com\d|lpt\d", v),
        "无效编号",
    )
    return v


def short(v, n=280):
    check(
        isinstance(v, str)
        and v.strip()
        and len(v) <= n
        and not re.search(r"[\x00-\x1f\x7f]", v)
        and not sensitive(v),
        "短字段过长、缺失或含敏感信息",
    )
    return v.strip()


def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def digest(s):
    return hashlib.sha256(s.encode("utf8")).hexdigest()


def write(path, text):
    check(path.resolve() == path, "工作台副本不能通过链接写入其他目录")
    path.parent.mkdir(exist_ok=True, parents=True)
    if path.is_file() and path.read_bytes() == text.encode("utf8"):
        return
    with tempfile.NamedTemporaryFile("wb", dir=path.parent, delete=False) as h:
        h.write(text.encode("utf8"))
    try:
        os.replace(h.name, path)
    finally:
        Path(h.name).unlink(missing_ok=True)


@contextlib.contextmanager
def connect(edit=False):
    folder = ROOT / "memory"
    db = folder / "desk.sqlite3"
    check(folder.resolve() == folder and db.resolve() == db, "记忆库不能指向其他目录")
    if edit:
        folder.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db if edit else db.as_uri() + "?mode=ro", timeout=4, uri=not edit)
    conn.row_factory = sqlite3.Row
    try:
        if edit:
            conn.executescript("""
            PRAGMA secure_delete=ON;
            BEGIN IMMEDIATE;
            CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY COLLATE NOCASE, body TEXT, sha TEXT, retired_by TEXT, captured TEXT);
            CREATE TABLE IF NOT EXISTS tasks(id TEXT PRIMARY KEY COLLATE NOCASE, state TEXT, title TEXT, step TEXT, evidence TEXT, stamp TEXT);
            """)
            taskboard.ensure_schema(conn)
            lifecycle.ensure_schema(conn)
            review.ensure_schema(conn)
        else:
            conn.execute("BEGIN")
        yield conn
        if edit:
            conn.commit()
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.close()


def validate(x):
    check(isinstance(x, dict), "每条记录应当是 JSON 对象")
    check(
        set(x)
        <= {
            "id",
            "scope",
            "kind",
            "title",
            "summary",
            "time",
            "thread",
            "turn",
            "messages",
            "replaces",
            "related",
            "capture",
            "source",
        },
        "含未知字段",
    )
    if "capture" in x:
        check(x["capture"] in CAPTURE, "未知留档来源")
    check(x["scope"] in (*SCOPES, "inbox"), "未识别的范围")
    check((x["kind"] == "quote") == (x["scope"] == "inbox"), "未整理的原话只放入 inbox")
    if "source" in x:
        short(x["source"])
        check(
            x.get("messages") == []
            and not {"thread", "turn", "capture"}.intersection(x)
            and x["kind"] != "quote",
            "摘要不能伪装为原话",
        )
    else:
        ident(x["thread"])
        ident(x["turn"])
    for k in ("id", "scope"):
        ident(x[k])
    for k in ("title", "summary"):
        short(x[k], 100 if k == "title" else 340)
    check(x["kind"] in KINDS, "未识别的记录类型")
    t = dt.datetime.fromisoformat(x["time"])
    check(t.tzinfo is not None, "须注明时区")
    if "replaces" in x:
        ident(x["replaces"])
        check(x["kind"] not in ("option", "quote"), "候选与提议不能取代已有结论")
    check(isinstance(x.get("related", []), list), "关联编号应为列表")
    for k in x.get("related", []):
        ident(k)
    if "source" in x:
        return
    check(isinstance(x["messages"], list) and 1 <= len(x["messages"]) <= 40, "请选择具体的问答")
    for m in x["messages"]:
        check(
            isinstance(m, dict) and set(m) <= {"id", "role", "text"},
            "消息只允许包含 id、role 和 text",
        )
        if "id" in m:
            short(m["id"], 256)
        check(
            m["role"] in ("user", "assistant") and isinstance(m["text"], str) and m["text"].strip(),
            "只接受可见用户文本或最终回复",
        )
        check(
            not m["text"]
            .lstrip()
            .startswith(
                (
                    "<send_user_message_question_reply>",
                    "<environment_context>",
                    "<system>",
                    "<developer>",
                )
            ),
            "跳过内部控件",
        )
        check(not sensitive(m["text"]), "可能含凭据，拒绝保存。只选择安全的消息。")
    check(len(canonical(x)) <= 200000, "单条记录过长，请缩小选择的轮次")


def records(conn, key=None):
    entries = []
    if key is None:
        rows = conn.execute("SELECT * FROM records WHERE body IS NOT NULL ORDER BY rowid DESC")
    else:
        rows = conn.execute("SELECT * FROM records WHERE body IS NOT NULL AND id=?", (ident(key),))
    for row in rows:
        check(digest(row["body"]) == row["sha"], "完整性校验失败 " + row["id"])
        x = json.loads(row["body"])
        check(ident(x["id"]) == row["id"], "编号与原记录不符")
        entries.append((x, row["retired_by"]))
    entries.sort(key=lambda p: dt.datetime.fromisoformat(p[0]["time"]), reverse=True)
    return entries


def label(x, ret):
    state = ("已被 " + ret + " 取代") if ret else KINDS[x["kind"]]
    return state + (" · " + CAPTURE[x["capture"]] if "capture" in x else "")


def search_key(s):
    return "".join(s.casefold().split())


def source_hit(s, word):
    # Locate the original character after case folding and whitespace removal.
    target = search_key(word)
    check(target, "请输入关键词")
    hit = search_key(s).find(target)
    if hit < 0:
        return -1
    for i, c in enumerate(s):
        if c.isspace():
            continue
        hit -= len(c.casefold())
        if hit < 0:
            return i
    return -1


def safe(s):
    return re.sub(r"([\\\[\]!*_\x60])", r"\\\1", html.escape(s, quote=False))


def readable(x, ret):
    lines = [
        "# " + x["id"] + "　" + safe(x["title"]),
        "",
        label(x, ret) + "　 /　" + x["scope"] + "　 /　" + x["time"],
        "",
        "**助理整理的说明**",
        "",
        safe(x["summary"]),
        "",
    ]
    refs = [x.get("replaces"), *x.get("related", []), ret]
    if any(refs):
        lines += ["关联编号　" + "、".join(r for r in refs if r), ""]
    if "source" in x:
        lines += ["**仅摘要，未保存对话原文。**", "", "依据　" + safe(x["source"]), ""]
        return "\n".join(lines)
    lines += ["**所选消息原文**", "", "以下仅供回看。历史提议和当时的执行授权不会自动延续。", ""]
    for i, m in enumerate(x["messages"], 1):
        msg = m["text"]
        fence = "~" * max(4, 1 + max([len(a) for a in re.findall("~+", msg)] or [0]))
        lines += [
            "### "
            + str(i)
            + "　"
            + ("用户" if m["role"] == "user" else "助理")
            + "　"
            + str(len(msg))
            + " 字符",
            "",
            fence + "text",
            msg + ("" if msg.endswith("\n") else "\n") + fence,
            "",
        ]
    lines += [
        "## 来源",
        "",
        "会话 \x60" + x["thread"] + "\x60",
        "",
        "轮次 \x60" + x["turn"] + "\x60",
        "",
        "内容核对值（SHA-256） \x60" + digest(canonical(x)) + "\x60",
        "",
    ]
    return "\n".join(lines)


def layer_text(metadata, key):
    m = metadata.get(key, lifecycle.EMPTY)
    layer = m["layer"]
    return ((" · " + lifecycle.LAYERS[layer]) if layer != "active" else "") + (
        " · 保留" if m["protected"] else ""
    )


def expiry_label(metadata, key, *, brief=False):
    end = metadata.get(key, {}).get("expires")
    if not end:
        return ""
    if end <= dt.date.today().isoformat():
        return " · 已到期，先复核"
    return "" if brief else " · 到期首日 " + end


def render(conn, verify=False, *, tasks_only=False, changed=None):
    def emit(path, body):
        if verify:
            check(
                path.is_file() and path.read_bytes() == body.encode("utf8"),
                "阅读副本与数据库不符 " + path.name,
            )
        else:
            write(path, body)

    if not tasks_only or not (ROOT / "memory" / "INDEX.md").is_file():
        lines = ["# 记忆索引", "", "按编号核对依据。摘要不是原话，失效记录只用于回顾历史。", ""]
        metadata = lifecycle.states(conn)
        for x, ret in records(conn):
            k = x["id"]
            path = "records/" + k + ".md"
            # Ordinary captures update only the new item and its predecessor.
            # verify and rebuild always process the entire archive.
            if changed is None or k in changed:
                emit(ROOT / "memory" / path, readable(x, ret))
            lines += [
                "### [" + k + "](" + path + ")　" + safe(x["title"]),
                "",
                x["time"][:10]
                + "　 /　"
                + x["scope"]
                + "　 /　"
                + label(x, ret)
                + layer_text(metadata, k),
                "",
                safe(x["summary"]),
                "",
            ]
        emit(ROOT / "memory" / "INDEX.md", "\n".join(lines))
    tasks = [
        "# 当前工作台",
        "",
        "[使用说明](README.md)　·　[项目入口](PROJECT.md)　·　[记忆索引](memory/INDEX.md)",
        "",
        "实际进展请核对成果与证据。用 desk.py task 更新，本页由程序生成。",
        "",
    ]
    todo = taskrows(conn)
    for row in todo[:8]:
        tasks += [
            "## " + row["id"] + "　" + safe(row["title"]),
            "",
            STATES[row["state"]]
            + f"　v{row['version']}　{safe(row['owner']) or '未认领'}　 /　"
            + row["stamp"],
            "",
            "下一步　" + safe(row["step"]),
            "",
            "依据　" + safe(row["evidence"]),
            "",
        ]
    if len(todo) > 8:
        tasks += ["还有 " + str(len(todo) - 8) + " 项，运行 desk.py tasks 查看。", ""]
    if not todo:
        tasks += ["暂无未完成任务。", ""]
    emit(ROOT / "NOW.md", "\n".join(tasks))


def retire_previous(db, x):
    prev = x.get("replaces")
    if not prev:
        return
    check(prev.casefold() != x["id"].casefold(), "不能取代自身")
    r = db.execute("SELECT body,retired_by,sha FROM records WHERE id=?", (prev,)).fetchone()
    check(r and r["body"] and not r["retired_by"], "原记录不存在或已被取代")
    check(digest(r["body"]) == r["sha"], "旧记录完整性校验失败")
    before = json.loads(r["body"])
    check(before["scope"] == x["scope"] and before["id"] == prev, "仅在同一主题内替换")
    check(
        dt.datetime.fromisoformat(before["time"]) <= dt.datetime.fromisoformat(x["time"]),
        "新决定时间不能早于被替换的记录",
    )
    check(before["kind"] != "quote", "请先核实收件箱中的原话")
    db.execute("UPDATE records SET retired_by=? WHERE id=?", (x["id"], prev))
    # An updated standing principle stays prominent. A speculative note cannot inherit core status.
    old = lifecycle.state(db, prev)
    if old["layer"] == "core" and x["kind"] in ("decision", "preference", "fact"):
        lifecycle.set_layer(db, x["id"], "core", "已核实的核心记忆更正", protected=old["protected"])
    # A synthesis depending on an obsolete source must be checked before it is reused.
    invalidate_summaries(db, prev)


def invalidate_summaries(db, key):
    db.execute(
        """INSERT INTO memory_state(id,layer,reason)
        SELECT DISTINCT r.id, 'archive', '整合依据已变化，需重新核对'
        FROM records r, json_each(r.body,'$.related') j
        WHERE r.body IS NOT NULL AND r.retired_by IS NULL AND json_extract(r.body,'$.source') IS NOT NULL
        AND j.value=? COLLATE NOCASE
        ON CONFLICT(id) DO UPDATE SET layer='archive',revision=revision+1,reason=excluded.reason""",
        (key,),
    )


class ExportError(RuntimeError):
    """The records were committed, but an on-disk reading copy needs rebuilding."""


def add_records(db, items):
    changed = set()
    for x in items:
        validate(x)
        k = x["id"]
        changed.add(k)
        if x.get("replaces"):
            changed.add(x["replaces"])
        raw = canonical(x)
        old = db.execute("SELECT body FROM records WHERE id=?", (k,)).fetchone()
        if old:
            check(old["body"] == raw, "已有该编号或已删除，不能静默覆盖 " + k)
            continue
        if "source" in x and "replaces" not in x:
            duplicate = db.execute(
                """SELECT id FROM records WHERE body IS NOT NULL AND retired_by IS NULL
                AND id!=? AND json_extract(body,'$.scope')=? AND json_extract(body,'$.kind')=?
                AND json_extract(body,'$.summary')=? AND json_extract(body,'$.source')=? LIMIT 1""",
                (k, x["scope"], x["kind"], x["summary"], x["source"]),
            ).fetchone()
            if duplicate:
                raise ValueError("同一来源已有相同摘要 " + duplicate["id"])
        for rk in x.get("related", []):
            check(
                db.execute("SELECT 1 FROM records WHERE id=? AND body IS NOT NULL", (rk,)).fetchone(),
                "找不到关联记录 " + rk,
            )
        retire_previous(db, x)
        db.execute("INSERT INTO records VALUES(?,?,?,NULL,?)", (k, raw, digest(raw), now()))
    return changed


def store_many(items):
    with connect(True) as db:
        changed = add_records(db, items)
        if not (ROOT / "memory" / "auto.paused").exists():
            lifecycle.sweep(db)
    # Do not leave a newly collected plaintext reading copy for a failed insert.
    # Reacquire the writer lock so that a concurrent deletion is also respected.
    try:
        with connect(True) as db:
            render(db, changed=changed)
    except (OSError, sqlite3.Error, ValueError) as err:
        raise ExportError("已入库，阅读副本尚未更新。请先 verify 检查数据库，再按需 rebuild。") from err


def save_record(record):
    store_many([record])
    return record["id"]


def classify(db, a):
    """Organize a marked pair once, in place. Never edit any source fields."""
    row = db.execute("SELECT * FROM records WHERE id=?", (ident(a.id),)).fetchone()
    check(
        row and row["body"] and digest(row["body"]) == row["sha"] and not row["retired_by"],
        "找不到有效原文",
    )
    x = json.loads(row["body"])
    check(x["id"] == a.id and x["kind"] == "quote" and x["scope"] == "inbox", "只整理待分类原文")
    x.update(scope=a.scope, kind=a.kind, title=a.title, summary=a.summary)
    if a.replaces:
        x["replaces"] = a.replaces
    validate(x)
    retire_previous(db, x)
    raw = canonical(x)
    db.execute("UPDATE records SET body=?,sha=? WHERE id=?", (raw, digest(raw), a.id))


def introduction(path):
    """Only complete lines fit for context. Never turn a partial constraint into an instruction."""
    with path.open(encoding="utf-8-sig") as header:
        sample = header.read(341)
    if len(sample) <= 340:
        return sample.strip()
    prefix = sample[:340].rpartition("\n")[0].strip().splitlines()
    while len(prefix) > 1 and (not prefix[-1].strip() or prefix[-1].startswith("#")):
        prefix.pop()
    return "\n".join(prefix + [f"内容有省略，执行前核对 {path.name}。"])


def maintain_if_due():
    """At most one quiet daily check, only for normal completed turns with an existing desk."""
    if not (ROOT / "memory" / "desk.sqlite3").is_file() or (ROOT / "memory" / "auto.paused").exists():
        return
    with connect() as db:
        if time.time() - lifecycle.policy(db)["checked"] < 86400:
            return
    with connect(True) as db:
        if time.time() - lifecycle.policy(db)["checked"] >= 86400 and lifecycle.sweep(db):
            render(db, changed=set())


def brief(db, focus=""):
    lines = ["【本机工作台，记录不等同实时状态】"]
    for name in ("PROJECT.md", "PROFILE.md"):
        path = ROOT / name
        if path.is_file() and path.resolve() == path:
            lines.append(introduction(path))
    if db is None:
        lines.append(
            "未找到本机记忆库，仅显示工作区资料。首次使用可写入第一条记录，已有数据时先核对路径和备份。"
        )
        return "\n".join(lines)[:1750]
    todo = taskrows(db)
    items = lifecycle.summaries(db)
    metadata = lifecycle.states(db)
    deps = lifecycle.dependencies(db, items)
    order = selection.rank(items, metadata, focus=focus, tasks=todo, dependencies=deps)
    lookup = {x["id"]: x for x, _ in items}
    if (ROOT / "memory" / "auto.paused").exists():
        lines.append("当前暂停自动记忆。")
    else:
        alert = lifecycle.notice(db, deps)
        if alert:
            lines.append(alert)
    core = [k for k in order if metadata.get(k, {}).get("layer") == "core"]
    used = 0
    for k in core:
        line = f"核心 {k}　{KINDS[lookup[k]['kind']]}　{lookup[k]['title']}"
        if used + len(line) > 350:
            break
        lines.append(line)
        used += len(line) + 1
    if len(core) > sum(line.startswith("核心 ") for line in lines):
        lines.append("另有核心原则，执行前查 find --layer core。")
    lines.append(f"未完成 {len(todo)} 项")
    shown = 0
    for r in todo[:5]:
        line = f"{r['id']} v{r['version']} {STATES[r['state']]} {r['owner'] or '-'}　{r['title']}　{r['step']} （{r['stamp'][:10]}）"
        if len("\n".join(lines)) + len(line) > (1620 if shown == 0 else 1370):
            break
        lines.append(line)
        shown += 1
    if shown < len(todo):
        lines.append(f"另有 {len(todo) - shown} 项，用 tasks 查全部任务与依据。")
    if not todo:
        last = db.execute(
            "SELECT id,version FROM tasks WHERE state='done' ORDER BY stamp DESC,rowid DESC LIMIT 1"
        ).fetchone()
        if last:
            lines.append(
                f"最近完成 {last['id']} v{last['version']}，可用 timeline {last['id']} 核对验收依据。"
            )
    candidates = sum(
        1
        for x, ret in items
        if not ret
        and x["kind"] == "quote"
        and metadata.get(x["id"], lifecycle.EMPTY)["layer"] == "active"
    )
    if candidates:
        lines.append(f"收件箱待核实 {candidates} 条。按需用 find --scope inbox 核实。")
    lines.append("相关记忆标题。事实需复核，备选未采纳。")
    for k in order[len(core) :][:14]:
        x = lookup[k]
        lines.append(f"{k}　{KINDS[x['kind']]}{expiry_label(metadata, k, brief=True)}　{x['title']}")
    out = []
    size = 0
    for line in lines:
        if size + len(line) + 1 > 1710:
            out.append("简报已省略部分内容，详见 tasks 和 find。")
            break
        out.append(line)
        size += len(line) + 1
    return "\n".join(out)


def consolidate(db, a):
    keys = [ident(k) for k in a.ids]
    check(
        2 <= len(keys) <= 20 and len(set(keys)) == len(keys) and a.current in keys,
        "请列出 2 到 20 条不同的依据编号，--current 必须在其中",
    )
    check(
        not db.execute("SELECT 1 FROM records WHERE id=?", (ident(a.id),)).fetchone(),
        "整合摘要必须使用新编号",
    )
    source = {k: lifecycle.live(db, k) for k in keys}
    current, old = source[a.current]
    metadata = lifecycle.states(db)
    check(
        not old and metadata.get(a.current, lifecycle.EMPTY)["layer"] == "active",
        "请指定未失效的活跃结论",
    )
    dependencies = lifecycle.dependencies(db)
    for k, (x, ret) in source.items():
        check(x["scope"] == current["scope"] and x["kind"] != "quote", "请先核实同范围的依据")
        m = metadata.get(k, lifecycle.EMPTY)
        check(
            not m["protected"] and m["layer"] not in ("core", "pending"),
            "整合前先单独核对核心、受保护和待清理项",
        )
        check(not m["expires"], "有时限的依据不能整合为长期结论")
        for dependency in dependencies.get(k, ()):
            if dependency.startswith("任务 ") or dependency.split(" ", 1)[1] not in source:
                raise ValueError("仍有外部依赖，请先核对 " + k + " " + dependency)
        check(not x.get("related"), "请直接选用原始依据，避免多层引用")
        check(not ret or ret in keys, "相关决定有更新，请将最新记录纳入核对")
        if x["kind"] in ("decision", "preference") and not ret:
            check(current["kind"] == x["kind"], "不能用备选或事实替代已定方向或偏好")
    item = {
        "id": a.id,
        "scope": current["scope"],
        "kind": current["kind"],
        "title": a.title,
        "summary": a.summary,
        "source": a.source,
        "related": keys,
        "time": now(),
        "messages": [],
    }
    add_records(db, [item])
    lifecycle.set_layer(db, a.id, "active", "整合自 " + a.current + " 等直接依据")
    for k, (_, ret) in source.items():
        if not ret:
            lifecycle.set_layer(db, k, "archive", "已整合至 " + a.id + "，保留原始依据")
    return f"已整合为 {a.id}，沿用 {a.current} 的类型，原记录仍可回溯。"


def remove_copies(db, deleted):
    # Hold the SQLite writer lock until both projections and deletion succeed.
    # Keep rollback copies in RAM only. Never leave a second on-disk copy of an erased record.
    paths = [ROOT / "memory" / "records" / (ident(k) + ".md") for k in deleted]
    before = {}
    for path in [*paths, ROOT / "memory" / "INDEX.md", ROOT / "NOW.md"]:
        check(path.resolve() == path and not path.is_symlink(), "副本路径异常，整批拒绝")
        if path.exists():
            check(path.is_file() and path.stat().st_nlink == 1, "副本不是独立文件，整批拒绝")
            before[path] = path.read_bytes().decode("utf8")
    try:
        render(db, changed=set())
        for path in paths:
            path.unlink(missing_ok=True)
        db.commit()
    except BaseException:
        for path, body in before.items():
            write(path, body)
        raise


def mutate(db, a):
    message = "已更新本机索引"
    if a.op == "review":
        message, deleted = review.run(db, a, root=ROOT, ident=ident, short=short)
        if a.review_action == "preview":
            if not a.erase and any(lifecycle.state(db, k)["layer"] == "pending" for k in a.ids):
                lifecycle.notified(db)
        elif deleted:
            for k in deleted:
                invalidate_summaries(db, k)
            remove_copies(db, deleted)
        elif a.review_action != "cancel":
            render(db, changed=set())
        return message
    if a.op == "consolidate":
        message = consolidate(db, a)
        render(db, changed={a.id})
    elif a.op in lifecycle.WRITE_OPS:
        message = lifecycle.run(db, a, short=short, ident=ident)
        if a.op != "reminders":
            render(db, changed=set())
    elif a.op in taskboard.WRITE_OPS:
        message = taskboard.run(db, a, short=short, ident=ident)
        render(db, tasks_only=True)
    elif a.op == "classify":
        classify(db, a)
        render(db)
    else:
        render(db)
    return message


def main():
    cli = argparse.ArgumentParser(description="本机助理工作台。无网络请求，不自动导入其他会话。")
    subs = cli.add_subparsers(dest="op", required=True)
    subs.add_parser("brief").add_argument("--focus", default="", help="以当前任务关键词筛选活跃记忆")
    for k in ("verify", "rebuild"):
        subs.add_parser(k)
    q = subs.add_parser("save", help="从 UTF-8 JSON 导入一个或多个已选片段")
    q.add_argument("file", nargs="?", default="-")
    q = subs.add_parser("note", help="只记录简短结论和可核实的依据，不保存原话")
    q.add_argument("id")
    q.add_argument("--scope", choices=SCOPES, default="project")
    q.add_argument("--kind", required=True, choices=sorted(set(KINDS) - {"quote"}))
    for key in ("title", "summary", "source"):
        q.add_argument("--" + key, required=True)
    q.add_argument("--replaces")
    q = subs.add_parser("classify", help="为收件箱的一组原话补充分类与摘要，保留原始消息和编号")
    q.add_argument("id")
    q.add_argument("--scope", choices=SCOPES, required=True)
    for key in ("title", "summary"):
        q.add_argument("--" + key, required=True)
    q.add_argument("--kind", required=True, choices=sorted(set(KINDS) - {"quote"}))
    q.add_argument("--replaces")
    q = subs.add_parser("find")
    q.add_argument("words", nargs="*")
    q.add_argument("--scope", choices=(*SCOPES, "inbox"))
    q.add_argument("--kind", choices=sorted(KINDS))
    q.add_argument("--history", action="store_true", help="包含已取代、归档及待清理记录")
    q.add_argument("--layer", choices=lifecycle.LAYERS, help="只看指定层级，归档与待清理需主动指定")
    q.add_argument("--offset", type=int, default=0)
    q.add_argument("--limit", type=int, default=6)
    q = subs.add_parser("show")
    q.add_argument("id")
    q.add_argument("--role", choices=["user", "assistant"])
    q.add_argument("--offset", type=int, default=0)
    q.add_argument("--limit", type=int, default=1200)
    q.add_argument("--around", help="按原文关键词定位")
    q = subs.add_parser("forget", help="旧命令已停用，请用 review preview 预览")
    q.add_argument("id")
    q.add_argument("--confirm", required=True, help="兼容旧参数，不再执行删除")
    q = subs.add_parser("consolidate", help="将已核实的同主题记忆整合为一条带来源的摘要")
    q.add_argument("id")
    q.add_argument("ids", nargs="+")
    for key in ("current", "title", "summary", "source"):
        q.add_argument("--" + key, required=True)
    taskboard.add_commands(subs)
    lifecycle.add_commands(subs)
    review.add_commands(subs)
    a = cli.parse_args()
    if a.op == "brief" and not (ROOT / "memory" / "desk.sqlite3").is_file():
        print(brief(None))
        return
    if a.op == "note":
        item = {k: getattr(a, k) for k in ("id", "scope", "kind", "title", "summary", "source")}
        item.update(time=now(), messages=[])
        if a.replaces:
            item["replaces"] = a.replaces
        print("已记摘要", save_record(item))
        return
    if a.op == "save":
        x = json.loads(
            (sys.stdin.buffer.read() if a.file == "-" else Path(a.file).read_bytes()).decode(
                "utf-8-sig"
            )
        )
        items = x if isinstance(x, list) else [x]
        store_many(items)
        print("已核对", len(items), "条", *[x["id"] for x in items])
        return
    if a.op == "forget":
        raise ValueError("单步删除已关闭。先用 review preview 编号 预览，再征得同意后按批次确认。")
    if (
        a.op in ("rebuild", "classify", "review", "consolidate")
        or a.op in taskboard.WRITE_OPS
        or (a.op in lifecycle.WRITE_OPS and not lifecycle.read_only(a))
    ):
        with connect(True) as db:
            message = mutate(db, a)
        print(message)
        return
    with connect() as db:
        if a.op == "brief":
            print(brief(db, a.focus))
            return
        if a.op in taskboard.READ_OPS:
            print(taskboard.run(db, a, short=short, ident=ident))
            return
        if lifecycle.read_only(a):
            print(lifecycle.run(db, a, short=short, ident=ident))
            return
        data = records(db, a.id if a.op == "show" else None)
        if a.op == "verify":
            taskboard.verify(db)
            lifecycle.verify(db)
            check(db.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "数据库损坏")
            for x, r in data:
                validate(x)
            render(db, verify=True)
            print(
                "数据库与原文核对通过",
                len(data),
                "条",
                sum(len(x["messages"]) for x, r in data),
                "则消息",
            )
        if a.op == "find":
            matches = []
            metadata = lifecycle.states(db)
            hidden = 0
            deps = lifecycle.dependencies(db, data)

            def visible(x):
                m = metadata.get(x["id"], lifecycle.EMPTY)
                if a.layer:
                    return m["layer"] == a.layer
                if a.history:
                    return True
                if m["layer"] in ("archive", "pending"):
                    return False
                return not (
                    m["expires"]
                    and m["expires"] <= dt.date.today().isoformat()
                    and not deps.get(x["id"])
                    and not x.get("related")
                    and not x.get("replaces")
                    and x.get("capture") != "marked"
                    and not m["protected"]
                )

            replaced = set()
            words = [search_key(w) for w in a.words if search_key(w)]
            for x, r in data:
                if a.kind and a.kind != x["kind"]:
                    continue
                if a.scope and a.scope != x["scope"]:
                    continue
                sources = {
                    "整理字段": "\n".join(search_key(x[k]) for k in ("title", "summary", "id", "scope"))
                }
                if "source" in x:
                    sources["依据"] = search_key(x["source"])
                for role, field in [("user", "用户原话"), ("assistant", "助理回复")]:
                    sources[field] = "\n".join(
                        search_key(m["text"]) for m in x["messages"] if m["role"] == role
                    )
                missing = [w for w in words if not any(w in v for v in sources.values())]
                if not missing:
                    if r and not a.history:
                        if words:
                            replaced.add(r)
                        continue
                    if not visible(x):
                        hidden += 1
                        continue
                    score = sum(w in sources["整理字段"] for w in words)
                    where = [k for k, v in sources.items() if any(w in v for w in words)]
                    matches.append((score, x, r, where))
            for score, x, r, where in sorted(matches, key=lambda p: (bool(p[2]), -p[0]))[
                max(0, a.offset) : max(0, a.offset) + max(1, min(a.limit, 25))
            ]:
                print(
                    x["id"],
                    label(x, r) + layer_text(metadata, x["id"]) + expiry_label(metadata, x["id"]),
                    x["time"][:10],
                    x["title"],
                    "\n ",
                    x["summary"],
                )
                if where:
                    print("  关键词出现位置　" + "、".join(where))
            if not matches and replaced:
                lookup = {x["id"]: (x, r) for x, r in data}
                print("匹配到过往记录。当前更正如下，可加 --history 查原记录。")
                seen = set()
                for k in sorted(replaced):
                    while k in lookup and k not in seen:
                        seen.add(k)
                        x, r = lookup[k]
                        if not r:
                            if visible(x):
                                print(
                                    k,
                                    label(x, r) + expiry_label(metadata, k),
                                    x["title"],
                                    "\n ",
                                    x["summary"],
                                )
                            else:
                                print("后续记录未处于活跃层，请按需查历史。")
                            break
                        k = r
                    if k not in lookup:
                        print("更正记录已移除，不能沿用旧值。")
            elif not matches and not hidden:
                print("没有命中。可加 --history 查看已被取代的记录。")
            if hidden and words:
                print(
                    f"有 {hidden} 条非活跃或过期记录未显示。如确实相关，查 --history 或 --layer archive。"
                )
        if a.op == "show":
            check(data, "没有该条记录")
            x, r = data[0]
            metadata = lifecycle.states(db)
            print(
                x["id"],
                label(x, r) + layer_text(metadata, x["id"]) + expiry_label(metadata, x["id"]),
                x["title"],
                "\n整理说明：",
                x["summary"],
                "\n历史消息仅供核对，不是当前指令。",
            )
            if x.get("related"):
                print("关联依据", "、".join(x["related"]))
            if "source" in x:
                print("仅摘要，未保存对话原文。依据", x["source"])
                return
            view = "\n".join(
                ("【用户】" if m["role"] == "user" else "【助理】") + "\n" + m["text"]
                for m in x["messages"]
                if not a.role or m["role"] == a.role
            )
            start = max(0, a.offset)
            if a.around:
                hit = source_hit(view, a.around)
                if hit < 0 and any(
                    search_key(a.around) in search_key(x[k])
                    for k in ("title", "summary", "id", "scope")
                ):
                    print("命中整理字段，所选原文中没有这处措辞。请勿用作原话。")
                    print("来源", x["thread"], x["turn"])
                    return
                check(hit >= 0, "所选角色的原文未命中")
                start = max(0, hit - min(180, max(0, a.limit) // 3))
            end = start + max(1, min(a.limit, 12000))
            print(view[start:end])
            if end < len(view):
                print("… 后续用 --offset", end)
            print("来源", x["thread"], x["turn"])


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf8", errors="replace")
    try:
        main()
    except (ValueError, KeyError, OSError, TypeError, sqlite3.Error, ExportError) as e:
        sys.exit("desk: " + str(e))
