"""Non-destructive memory state. The caller owns one SQLite transaction."""

import datetime as dt
import hashlib
import json
import re
import time

import selection

LAYERS = {"core": "核心", "active": "活跃", "archive": "归档", "pending": "待清理"}
EMPTY = {
    "layer": "active",
    "revision": 0,
    "reason": "",
    "expires": "",
    "uses": 0,
    "last_used": "",
    "protected": 0,
}
REF = re.compile(r"(?<![A-Za-z0-9_-])[A-Za-z0-9][A-Za-z0-9_-]{0,58}(?![A-Za-z0-9_-])")
READ_OPS = {"health"}
WRITE_OPS = {"layer", "use", "sweep", "reminders"}


def ensure_schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS memory_state(
        id TEXT PRIMARY KEY COLLATE NOCASE, layer TEXT NOT NULL DEFAULT 'active'
        CHECK(layer IN ('active','core','archive','pending')),
        revision INTEGER NOT NULL DEFAULT 1,reason TEXT NOT NULL DEFAULT '',
        expires TEXT NOT NULL DEFAULT '',uses INTEGER NOT NULL DEFAULT 0,
        last_used TEXT NOT NULL DEFAULT '',protected INTEGER NOT NULL DEFAULT 0
        CHECK(protected IN (0,1)))""")
    db.execute("""CREATE TABLE IF NOT EXISTS memory_policy(
        id INTEGER PRIMARY KEY CHECK(id=1), threshold INTEGER NOT NULL DEFAULT 5,
        quiet_until INTEGER NOT NULL DEFAULT 0, notified TEXT NOT NULL DEFAULT '',
        checked INTEGER NOT NULL DEFAULT 0)""")
    db.execute("INSERT OR IGNORE INTO memory_policy(id) VALUES(1)")


def exists(db, table):
    return (
        db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone()
        is not None
    )


def states(db):
    if not exists(db, "memory_state"):
        return {}
    return {r["id"]: dict(r) for r in db.execute("SELECT * FROM memory_state")}


def state(db, key):
    if not exists(db, "memory_state"):
        return dict(EMPTY)
    r = db.execute("SELECT * FROM memory_state WHERE id=?", (key,)).fetchone()
    return dict(r) if r else dict(EMPTY)


def live(db, k):
    row = db.execute("SELECT * FROM records WHERE id=? AND body IS NOT NULL", (k,)).fetchone()
    if not row or row["id"] != k:
        raise ValueError("编号无效、已清除或大小写不符")
    if hashlib.sha256(row["body"].encode()).hexdigest() != row["sha"]:
        raise ValueError("记录校验失败，请先核对数据库")
    return json.loads(row["body"]), row["retired_by"]


def summaries(db):
    """SQLite projects only short fields. Never deliver raw messages to the selection engine."""
    fields = ("scope", "kind", "title", "summary", "time", "related", "replaces", "source", "capture")
    columns = ",".join("json_extract(body,'$." + k + "') AS " + k for k in fields)
    sql = f"SELECT id, retired_by, {columns} FROM records WHERE body IS NOT NULL ORDER BY rowid DESC"
    result = []
    for row in db.execute(sql):
        x = {k: row[k] for k in ("id", *fields) if row[k] is not None}
        if "related" in x:
            x["related"] = json.loads(x["related"])
        result.append((x, row["retired_by"]))
    return result


def dependencies(db, items=None):
    if items is None:
        items = summaries(db)
    keys = {x["id"].lower(): x["id"] for x, _ in items}
    refs = {}

    def add(key, label):
        exact = keys.get(key.lower())
        if exact:
            refs.setdefault(exact, set()).add(label)

    for x, retired in items:
        for key in x.get("related", []):
            add(key, "关联 " + x["id"])
        if x.get("replaces"):
            add(x["replaces"], "更正 " + x["id"])
        if retired:
            add(retired, "旧版 " + x["id"])
        for key in REF.findall(" ".join(x.get(name, "") for name in ("source", "title", "summary"))):
            if x["id"].lower() != key.lower():
                add(key, "依据 " + x["id"])
    if exists(db, "tasks"):
        for task in db.execute("SELECT * FROM tasks WHERE state!='done'"):
            for key in REF.findall(" ".join(task[k] for k in ("title", "step", "evidence"))):
                add(key, "任务 " + task["id"] + " v" + str(task["version"]))
    return {k: sorted(v) for k, v in refs.items()}


def set_layer(db, key, layer, reason, *, protected=False):
    """Moving a record never renews its validity period."""
    expiry = state(db, key)["expires"]
    db.execute(
        """INSERT INTO memory_state(id,layer,reason,protected,expires) VALUES(?,?,?,?,?)
        ON CONFLICT(id) DO UPDATE SET layer=excluded.layer,reason=excluded.reason,
        protected=excluded.protected,expires=excluded.expires,revision=revision+1""",
        (key, layer, reason, int(protected), expiry),
    )


def require_current(db, item):
    """An archived synthesis cannot be used once its evidence has changed."""
    if "source" not in item:
        return
    related = item.get("related", [])
    for key in related:
        row = db.execute(
            "SELECT retired_by FROM records WHERE id=? AND body IS NOT NULL", (key,)
        ).fetchone()
        if not row or (row[0] and row[0] not in related):
            raise ValueError("整合依据已经变化，请核对原记录并重新整理")


def read_only(a):
    if a.op == "layer":
        return not a.set and a.expires is None and a.protect is None
    if a.op == "reminders":
        return a.threshold is None and a.days is None
    return a.op in READ_OPS


def policy(db):
    if exists(db, "memory_policy"):
        row = db.execute("SELECT * FROM memory_policy WHERE id=1").fetchone()
        if row:
            return dict(row)
    return {"threshold": 5, "quiet_until": 0, "notified": "", "checked": 0}


def pending(db, refs=None):
    if not exists(db, "memory_state"):
        return []
    rows = db.execute("""SELECT s.id,s.revision FROM memory_state s JOIN records r ON r.id=s.id
        WHERE layer='pending' AND protected=0 AND r.body IS NOT NULL AND r.retired_by IS NULL ORDER BY s.id""").fetchall()
    if not rows:
        return []
    if refs is None:
        refs = dependencies(db)
    return [(r["id"], r["revision"]) for r in rows if not refs.get(r["id"])]


def signature(queue):
    return hashlib.sha256(json.dumps(queue).encode()).hexdigest()


def notified(db):
    queue = pending(db)
    if queue:
        db.execute(
            "UPDATE memory_policy SET notified=?,quiet_until=? WHERE id=1",
            (signature(queue), int(time.time()) + 86400),
        )


def notice(db, refs=None):
    cfg = policy(db)
    if not cfg["threshold"] or cfg["quiet_until"] > time.time():
        return ""
    queue = pending(db, refs)
    if len(queue) < cfg["threshold"] or signature(queue) == cfg["notified"]:
        return ""
    return f"有 {len(queue)} 条待核实清理项。合适时查 health，预览后再征询用户，未经确认不删除。"


def findings(db):
    items = summaries(db)
    meta = states(db)
    refs = dependencies(db, items)
    return items, meta, refs, selection.inspect_items(items, meta, dependencies=refs)


def sweep(db):
    """Only unambiguous items are held back. A sweep can never delete anything."""
    items, meta, refs, tips = findings(db)
    lookup = {x["id"]: (x, r) for x, r in items}
    moved = []
    for tip in tips:
        k = tip["id"]
        x, retired = lookup[k]
        m = meta.get(k, EMPTY)
        if (
            tip["action"] == "pending"
            and tip["code"] in ("expired", "duplicate")
            and m["layer"] == "active"
            and not (
                m["protected"]
                or retired
                or refs.get(k)
                or x.get("related")
                or x.get("replaces")
                or x.get("capture") == "marked"
            )
            and x["kind"] in ("fact", "option")
            and k not in moved
        ):
            set_layer(db, k, "pending", tip["reason"])
            moved.append(k)
    db.execute("UPDATE memory_policy SET checked=? WHERE id=1", (int(time.time()),))
    return moved


def health(db, limit):
    items, meta, refs, tips = findings(db)
    counts = dict.fromkeys(LAYERS, 0)
    retired = 0
    titles = {}
    queue = []
    for x, ret in items:
        k = x["id"]
        titles[k] = x["title"]
        m = meta.get(k, EMPTY)
        if ret:
            retired += 1
        else:
            counts[m["layer"]] += 1
            if m["layer"] == "pending":
                reason = m["reason"] or "需人工确认"
                guard = "（被引用，不能批量删除）" if refs.get(k) else ""
                queue.append(f"{k}　{x['title']}　{reason}{guard}")
    tombstones = db.execute("SELECT COUNT(*) FROM records WHERE body IS NULL").fetchone()[0]
    lines = [
        "记忆健康检查　"
        + "　".join(f"{label} {counts[layer]}" for layer, label in LAYERS.items())
        + f"　已取代 {retired}　已删除占位 {tombstones}",
        "待清理仅表示暂时不参与日常检索。实际删除须按本次预览单独确认。",
    ]
    if queue:
        lines += ["待清理项目"] + queue[:limit]
    if len(queue) > limit:
        lines.append("清单有省略，用 find --layer pending 分页核对。")
    for tip in tips[:limit]:
        k = tip["id"]
        related = tip.get("related") or []
        lines.append(
            f"{k}　{titles[k]}　{tip['reason']}"
            + ("　相关 " + " ".join(related[:6]) if related else "")
        )
    if len(tips) > limit:
        lines.append(f"另有 {len(tips) - limit} 条建议，可调高 --limit。")
    if not tips and not queue:
        lines.append("当前未发现需要整理的项目。")
    lines.append(reminder_status(db))
    return "\n".join(lines)


def reminder_status(db):
    cfg = policy(db)
    status = f"达到 {cfg['threshold']} 条时提醒" if cfg["threshold"] else "主动提醒已关闭"
    if cfg["quiet_until"] > time.time():
        status += "，暂缓至 " + dt.datetime.fromtimestamp(cfg["quiet_until"]).astimezone().isoformat(
            timespec="minutes"
        )
    return status


def verify(db):
    metadata = states(db)
    if not metadata:
        return
    for k, m in metadata.items():
        x, _ = live(db, k)
        if m["layer"] not in LAYERS or m["revision"] < 1 or m["uses"] < 0:
            raise ValueError("记忆状态异常 " + k)
        if m["expires"]:
            dt.date.fromisoformat(m["expires"])
            if x["kind"] not in ("option", "fact") or m["layer"] == "core":
                raise ValueError("到期日与记忆属性冲突 " + k)
        if m["last_used"]:
            dt.datetime.fromisoformat(m["last_used"])


def add_commands(subs):
    q = subs.add_parser("layer", help="选择层级、保护或设置事实与备选的到期日")
    q.add_argument("id")
    q.add_argument("--set", choices=LAYERS)
    q.add_argument("--reason")
    q.add_argument("--expires", help="到期首日 YYYY-MM-DD，清除用 none")
    guards = q.add_mutually_exclusive_group()
    guards.add_argument("--protect", action="store_true", default=None)
    guards.add_argument("--unprotect", action="store_false", dest="protect", default=None)
    q.add_argument("--version", type=int)
    q = subs.add_parser("use", help="确实采用后计次，可用 --wake 唤醒归档")
    q.add_argument("id")
    q.add_argument("--wake", action="store_true")
    q = subs.add_parser("health", help="仅读取短字段并给出记忆整理建议")
    q.add_argument("--limit", type=int, default=15)
    subs.add_parser("sweep", help="筛选高置信候选到待清理层，不删除")
    q = subs.add_parser("reminders", help="设置提醒阈值和暂缓天数")
    q.add_argument("--threshold", type=int)
    q.add_argument("--days", type=int)


def run(db, a, *, short, ident):
    if a.op == "health":
        return health(db, max(1, min(a.limit, 200)))
    if a.op == "reminders":
        if a.threshold is not None:
            if not 0 <= a.threshold <= 10000:
                raise ValueError("提醒阈值须为 0 到 10000")
            db.execute("UPDATE memory_policy SET threshold=?,notified='' WHERE id=1", (a.threshold,))
        if a.days is not None:
            if not 0 <= a.days <= 3650:
                raise ValueError("暂缓天数须为 0 到 3650")
            db.execute(
                "UPDATE memory_policy SET quiet_until=?,notified='' WHERE id=1",
                (int(time.time()) + 86400 * a.days,),
            )
        return reminder_status(db)
    if a.op == "sweep":
        moved = sweep(db)
        return f"转为待清理 {len(moved)} 条，未删除。" + " ".join(moved[:20])
    k = ident(a.id)
    x, ret = live(db, k)
    old = state(db, k)
    if a.op == "use":
        require_current(db, x)
        if ret or x["kind"] == "quote" or old["layer"] == "pending":
            raise ValueError("先核实有效结论，待清理项需明确恢复")
        if old["expires"] and old["expires"] <= dt.date.today().isoformat():
            raise ValueError("已到期，先复核并修正有效期")
        if old["layer"] == "archive":
            if old["protected"]:
                raise ValueError("先核实并解除用户保留保护")
            if not a.wake:
                raise ValueError("归档项须明确使用 --wake 唤醒")
            set_layer(db, k, "active", "再次用于当前任务", protected=old["protected"])
        db.execute(
            """INSERT INTO memory_state(id,uses,last_used) VALUES(?,1,?)
          ON CONFLICT(id) DO UPDATE SET uses=uses+1,last_used=excluded.last_used,revision=revision+1""",
            (k, dt.datetime.now().astimezone().isoformat(timespec="seconds")),
        )
    elif a.set or a.expires is not None or a.protect is not None:
        if ret:
            raise ValueError("不能重新激活已被取代的结论")
        if a.version is not None and a.version != old["revision"]:
            raise ValueError("记忆状态版本已变化，请重新核对")
        reason = short(a.reason, 150)
        layer = a.set or old["layer"]
        protected = old["protected"] if a.protect is None else a.protect
        if old["protected"] and protected and layer != old["layer"]:
            raise ValueError("请先核实并解除用户保留保护")
        if layer == "core" and x["kind"] not in ("decision", "preference", "fact"):
            raise ValueError("核心仅用于已采纳决定、稳定偏好或已核实事实")
        if layer == "pending" and (protected or old["layer"] == "core" or dependencies(db).get(k)):
            raise ValueError("核心、保留或仍有依赖的记录不能列为待清理")
        if layer in ("pending", "archive") and old["layer"] == "core":
            raise ValueError("核心需先明确调回活跃")
        if layer == "archive" and dependencies(db).get(k):
            raise ValueError("存在引用，先核实依赖关系")
        expiry = old["expires"]
        if layer in ("core", "active"):
            require_current(db, x)
        if a.expires is not None:
            if a.expires == "none":
                expiry = ""
            else:
                if layer != "active" or protected or x["kind"] not in ("fact", "option"):
                    raise ValueError("到期日只适用于未受保护的活跃事实或备选")
                expiry = dt.date.fromisoformat(a.expires).isoformat()
        if expiry and layer == "core":
            raise ValueError("有到期日的记忆不能直接提升为核心，请先核对长期有效性")
        if (
            expiry
            and expiry <= dt.date.today().isoformat()
            and layer == "active"
            and old["layer"] != "active"
        ):
            raise ValueError("已到期，请核实后用 --expires 更新或清除期限")
        set_layer(db, k, layer, reason, protected=protected)
        db.execute("UPDATE memory_state SET expires=? WHERE id=?", (expiry, k))
    m = state(db, k)
    refs = dependencies(db).get(k, [])
    return (
        f"{k} v{m['revision']}　"
        + ("已取代" if ret else LAYERS[m["layer"]])
        + ("　用户保留" if m["protected"] else "")
        + f"　复用 {m['uses']} 次"
        + ("　到期首日 " + m["expires"] if m["expires"] else "")
        + "　"
        + m["reason"]
        + ("　引用 " + "、".join(refs) if refs else "")
    )
