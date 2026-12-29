"""Single-workspace tasks. The caller owns the SQLite transaction and commit."""

import datetime as dt
import re

WRITE_OPS = frozenset({"task", "claim", "handoff"})
READ_OPS = frozenset({"tasks", "timeline"})
STATES = {
    "next": "待推进",
    "running": "执行中，需复核",
    "waiting": "待确认",
    "blocked": "有阻塞",
    "done": "已完成",
}


def ensure_schema(db):
    """Extend a basic tasks table and preserve its starting point exactly once."""
    columns = {row[1] for row in db.execute("PRAGMA table_info(tasks)")}
    if "owner" not in columns:
        db.execute("ALTER TABLE tasks ADD COLUMN owner TEXT NOT NULL DEFAULT ''")
        db.execute("UPDATE tasks SET owner='legacy' WHERE state='running'")
    if "version" not in columns:
        db.execute("ALTER TABLE tasks ADD COLUMN version INTEGER NOT NULL DEFAULT 1")
    if not db.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='task_history'"
    ).fetchone():
        db.execute("""
            CREATE TABLE task_history (
                id TEXT COLLATE NOCASE NOT NULL, version INTEGER NOT NULL,
                state TEXT NOT NULL, title TEXT NOT NULL, step TEXT NOT NULL,
                evidence TEXT NOT NULL, stamp TEXT NOT NULL, owner TEXT NOT NULL,
                action TEXT NOT NULL, actor TEXT NOT NULL,
                PRIMARY KEY (id, version)
            )
        """)
        db.execute("""
            INSERT INTO task_history
            SELECT id,version,state,title,step,evidence,stamp,owner,'导入','' FROM tasks
        """)


def verify(db):
    """Require every task to have a contiguous history ending at its current row."""
    gap = db.execute("""
        SELECT h.id FROM task_history h LEFT JOIN tasks t ON h.id=t.id
        GROUP BY h.id HAVING t.id IS NULL OR MIN(h.version)<>1
          OR MAX(h.version)<>COUNT(*) OR COUNT(*)<>t.version LIMIT 1
    """).fetchone()
    mismatch = db.execute("""
        SELECT id,version,state,title,step,evidence,stamp,owner FROM tasks
        EXCEPT SELECT id,version,state,title,step,evidence,stamp,owner FROM task_history
        LIMIT 1
    """).fetchone()
    if gap or mismatch:
        raise ValueError("任务历史与当前版本不一致，请检查数据库和备份")


def add_commands(subs):
    task = subs.add_parser("task", help="新增任务，更新时带 --version，执行中还需 --owner")
    task.add_argument("id")
    task.add_argument("--title", help="新增时必填，更新时可以省略")
    task.add_argument("--state", required=True, choices=STATES)
    task.add_argument("--step", required=True, help="下一步或完成后的说明")
    task.add_argument("--evidence", required=True, help="可核对的依据或验收结果")
    task.add_argument("--version", type=int)
    task.add_argument("--owner")
    claim = subs.add_parser("claim", help="认领一项待推进任务")
    handoff = subs.add_parser("handoff", help="转交、退回或在确认中断后接管任务")
    for parser in (claim, handoff):
        parser.add_argument("id")
        parser.add_argument("--owner", required=True, help="认领者或交接前的负责人")
        parser.add_argument("--version", required=True, type=int)
    handoff.add_argument("--step", required=True)
    handoff.add_argument("--evidence", required=True)
    handoff.add_argument("--to", help="接手者，省略则退回待推进")
    handoff.add_argument(
        "--recover", action="store_true", help="已核实原会话中断，接管时需指定 --to 并写明依据"
    )
    tasks = subs.add_parser("tasks", help="列出任务、负责人和版本")
    tasks.add_argument("--all", action="store_true", help="含已完成任务")
    timeline = subs.add_parser("timeline", help="按版本查看任务进展和交接依据")
    timeline.add_argument("id")


def taskrows(db, allrows=False):
    return db.execute(
        """
        SELECT * FROM tasks WHERE ? OR state!='done'
        ORDER BY CASE state WHEN 'running' THEN 0 WHEN 'next' THEN 1
                 WHEN 'blocked' THEN 2 WHEN 'waiting' THEN 3 ELSE 4 END, stamp DESC, id
    """,
        (allrows,),
    ).fetchall()


def _format(row):
    return (
        f"{row['id']} v{row['version']} {STATES[row['state']]} {row['title']}  "
        f"负责人 {row['owner'] or '无'}  {row['stamp']}\n"
        f"  下一步  {row['step']}\n  依据  {row['evidence']}"
    )


def _owner(name, short):
    if not name or not re.fullmatch(r"[\w][\w.-]{0,63}", name):
        raise ValueError(
            "请用 --owner 或 --to 提供负责人，限 64 个字母、汉字、数字、下划线、点或短横线"
        )
    return short(name, 64)


def _change(old, a, short):
    """Return the new fields, action and actor after checking the expected snapshot."""
    title, owner, state = old["title"], old["owner"], old["state"]
    if a.version != old["version"]:
        raise ValueError(f"版本冲突，当前为 v{old['version']}。先读 timeline，核对进度后再更新")
    if a.op == "claim":
        if state != "next" or owner:
            raise ValueError("只能认领待推进任务，请先核对任务状态和负责人")
        actor = _owner(a.owner, short)
        return title, "running", actor, old["step"], old["evidence"], "认领", actor

    step, evidence = short(a.step), short(a.evidence)
    if state == "running":
        if _owner(a.owner, short) != owner:
            raise ValueError("负责人与当前记录不一致，请先核对交接进度")
    elif a.op == "handoff" or a.owner is not None:
        raise ValueError("只有执行中的任务可以交接或指定当前负责人")

    if a.op == "handoff":
        target = _owner(a.to, short) if a.to is not None else ""
        if a.recover and not target:
            raise ValueError("中断接管需指定 --to 和核实中断的依据")
        if target == owner:
            raise ValueError("接手者不能与原负责人相同")
        action = "中断接管" if a.recover else ("转交" if target else "退回")
        return (
            title,
            "running" if target else "next",
            target,
            step,
            evidence,
            action,
            target if a.recover else owner,
        )

    if state == "done" and a.state != "next":
        raise ValueError("如需重开已完成任务，请明确改为 next 并写明依据")
    if a.state == "running" and state != "running":
        raise ValueError("先把任务设为 next，再用 claim 认领")
    if state == "running" and a.state == "next":
        raise ValueError("退回待推进请用 handoff 并省略 --to")
    if a.title is not None:
        title = short(a.title, 65)
    action = "重开" if state == "done" else ("完成" if a.state == "done" else "更新")
    return title, a.state, owner if a.state == "running" else "", step, evidence, action, owner


def run(db, a, *, short, ident):
    """Run one command. Emit the returned text only after a successful commit."""
    if a.op == "tasks":
        rows = taskrows(db, a.all)
        return "\n".join(map(_format, rows)) or ("暂无任务。" if a.all else "暂无未完成任务。")
    key = ident(short(a.id, 59))
    if a.op == "timeline":
        rows = db.execute("SELECT * FROM task_history WHERE id=? ORDER BY version", (key,)).fetchall()
        if not rows:
            raise ValueError("找不到该任务的历史")
        return "\n".join(f"{row['action']} {row['actor']}  {_format(row)}" for row in rows)

    if a.op not in WRITE_OPS or not db.in_transaction:
        raise ValueError("任务写入需要在事务中执行")
    old = db.execute("SELECT * FROM tasks WHERE id=?", (key,)).fetchone()
    stamp = dt.datetime.now().astimezone().isoformat(timespec="seconds")
    if old is None:
        if a.op != "task" or a.version is not None:
            raise ValueError("找不到该任务，请先用 task 创建")
        if a.state == "running" or a.owner is not None:
            raise ValueError("新任务请先设为 next，再用 claim 认领")
        if a.title is None:
            raise ValueError("创建任务需要 --title")
        action, actor = "创建", ""
        db.execute(
            """
            INSERT INTO tasks(id,state,title,step,evidence,stamp) VALUES(?,?,?,?,?,?)
        """,
            (key, a.state, short(a.title, 65), short(a.step), short(a.evidence), stamp),
        )
    else:
        title, state, owner, step, evidence, action, actor = _change(old, a, short)
        updated = db.execute(
            """
            UPDATE tasks SET title=?,state=?,owner=?,step=?,evidence=?,stamp=?,version=version+1
            WHERE id=? AND version=?
        """,
            (title, state, owner, step, evidence, stamp, key, a.version),
        )
        if updated.rowcount != 1:
            raise ValueError("版本冲突，请重新核对进度")
    db.execute(
        """
        INSERT INTO task_history SELECT id,version,state,title,step,evidence,stamp,owner,?,?
        FROM tasks WHERE id=?
    """,
        (action, actor, key),
    )
    return action + "  " + _format(db.execute("SELECT * FROM tasks WHERE id=?", (key,)).fetchone())
