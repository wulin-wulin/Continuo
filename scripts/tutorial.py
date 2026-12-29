"""Persist only the tutorial route and lesson progress. No messages or hook state."""

import argparse
import json
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
from contextlib import closing
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]
INITIAL = ("offered", "full", "quick", "learn", "dismiss")
COMMANDS = (*INITIAL, "status", "next", "skip", "pause", "resume", "restart", "demo")
INVITE = (
    "要不要先体验一下项目助理？"
    "可以选 A 完整教程、B 快速配置、C 直接工作，边用边学，或 D 跳过，以后不再询问。"
    "是否开启自动留档由你另行选择。"
)
LESSONS = {
    "intro": (
        "认识助理",
        (
            "同一个工作区可以换对话。助理根据已写入的目标、决定、任务和证据接手。"
            "试着说“只告诉我最值得做的一步”。如果项目还是空白，可以先聊目标。"
        ),
    ),
    "memory": (
        "选择记忆方式",
        (
            "默认只整理摘要。可先运行 {python} scripts/doctor.py 看当前状态。"
            "Windows 用户若希望保留关键对话原文，先说明本地明文存储，征得同意后使用 "
            "{python} scripts/configure.py enable，再由用户在客户端审阅启用。"
            "想测试时，让用户另发一条无敏感信息的消息，如“【留档】请回复收到了松果”。"
            "等该轮结束后查 doctor 和实际档案，不能把配置文件或上完这课当作验证。"
            "选择摘要模式可直接继续。"
        ),
    ),
    "project": (
        "认识项目",
        (
            "你想交付什么，怎样算完成？已有材料在哪里，希望我怎么反馈？"
            "已明确的内容直接整理到 PROJECT.md 和 PROFILE.md。"
            "不重复提问，也不用一次答完。可以先确认一件要做的事和验收依据。"
        ),
    ),
    "return": (
        "换一条对话",
        (
            "先核对已写入的真实目标和下一步。在原会话中请用户另开同一工作区的对话，问"
            "“继续教程。上次停在哪里，下一步做什么，依据在哪？”"
            "若已换到另一条对话，读简报并核对项目页与任务后反馈，不必再次换对话。没有资料就如实说明。"
        ),
    ),
    "handoff": (
        "体验协作",
        (
            "把一项工作分为起草和验收，两条会话各自确认负责人、版本和证据。"
            "若只想体验，可运行 {python} scripts/tutorial.py demo 查看隔离演示。"
            "演示使用真实命令模拟两个角色，不会派发智能体或更改你的项目任务。"
        ),
    ),
}
ROUTES = {"full": tuple(LESSONS), "quick": ("memory", "project")}
SUMMARY = {
    "new": "尚未询问是否开始教程。",
    "offered": "已邀请，等待用户选择，不再主动询问。",
    "learn": "边用边学。优先实际工作，按需介绍用到的功能。",
    "dismiss": "已关闭新手引导。可主动要求重新开始。",
    "paused": "教程已暂停，可从当前步骤继续。",
    "done": "教程已结束。实际配置与验证状态请用 doctor 查看。",
}


class Progress(NamedTuple):
    state: str = "new"
    route: str = "full"
    marks: str = ""  # '+' covered, '-' skipped
    version: int = 0

    def report(self, python):
        lines = [f"教程进度 v{self.version}"]
        if self.state in SUMMARY:
            lines.append(SUMMARY[self.state])
        if self.state in (*ROUTES, "paused", "done"):
            for i, lesson in enumerate(ROUTES[self.route]):
                mark = self.marks[i : i + 1]
                label = {"+": "已学", "-": "已跳过"}.get(mark, "待学")
                if i == len(self.marks):
                    label = "当前"
                lines.append(f"{i + 1}. {LESSONS[lesson][0]}　{label}")
            if self.state in ROUTES:
                lesson = ROUTES[self.route][len(self.marks)]
                lines.append(LESSONS[lesson][1].format(python=python))
        return "\n".join(lines)


def _location(root):
    root = root.resolve()
    marker = root / ".project-assistant.json"
    if not marker.is_file() or marker.resolve() != marker:
        raise ValueError("请在已安装的助理工作区内使用教程。")
    meta = json.loads(marker.read_text(encoding="utf-8"))
    if not isinstance(meta, dict) or meta.get("product") != "project-assistant":
        raise ValueError("请先检查工作区标识。")
    path = root / "memory" / "tutorial.sqlite3"
    if path.parent.resolve() != path.parent:
        raise ValueError("请核对教程进度文件的路径。")
    for suffix in ("", "-journal", "-wal", "-shm"):
        item = path.with_name(path.name + suffix)
        # A concurrent SQLite writer can create and remove a journal between two
        # filesystem calls. Check each entry from a single, non-following stat.
        try:
            attrs = item.lstat()
        except FileNotFoundError:
            continue
        if (
            not stat.S_ISREG(attrs.st_mode)
            or attrs.st_nlink > 1
            or getattr(attrs, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ValueError("请核对教程进度文件的路径。")
    launcher = r".\.continuo\python\python.exe" if meta.get("runtime") else "python"
    return path, launcher + " -X utf8 -B"


def _row(db):
    row = db.execute("SELECT state, route, marks, version FROM progress WHERE id = 1").fetchone()
    if row is None:
        return Progress()
    p = Progress(*row)
    if (
        p.route not in ROUTES
        or p.state not in (*ROUTES, *SUMMARY)
        or (p.state in ROUTES and p.state != p.route)
        or not isinstance(p.marks, str)
        or not set(p.marks) <= {"+", "-"}
        or len(p.marks) > len(ROUTES[p.route])
        or (p.state == "done" and len(p.marks) != len(ROUTES[p.route]))
        or (p.state in (*ROUTES, "paused") and len(p.marks) == len(ROUTES[p.route]))
        or not isinstance(p.version, int)
        or p.version < 1
    ):
        raise ValueError("教程进度异常，请检查备份。")
    return p


def _read(path):
    if not path.exists() or path.stat().st_size == 0:
        return Progress()
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        return _row(db)


def mode(root: Path) -> str:
    """Return a short state without initializing any files."""
    path, _ = _location(root)
    return _read(path).state


def hint(root: Path) -> str:
    """Read-only prompt for the main assistant, independent of hook delivery."""
    path, python = _location(root)
    p = _read(path)
    if p.state == "new":
        return (
            "首次使用。先回应当前任务。仅主会话在准备邀请时运行 "
            f"{python} scripts/tutorial.py offered，仅当返回邀请时询问一次。"
        )
    if p.state in ROUTES:
        route = ROUTES[p.route]
        return (
            f"教程 {len(p.marks) + 1}/{len(route)}　{LESSONS[route[len(p.marks)]][0]}。"
            f"优先处理当前请求，继续引导时运行 {python} scripts/tutorial.py status。"
        )
    return ""


def _advance(p, action):
    if action == "restart":
        return Progress("full")
    if action in ROUTES:
        if action == p.route and p.state in (action, "paused"):
            return p._replace(state=action)
        return Progress(action, action)
    if action in ("learn", "dismiss", "offered"):
        return p._replace(state=action)
    if action == "resume":
        if p.state == "done":
            return p
        if len(p.marks) == len(ROUTES[p.route]):
            return Progress("full")
        return p._replace(state=p.route)
    if p.state not in ROUTES:
        raise ValueError("没有进行中的教程。可以先选择完整教程或快速配置。")
    if action == "pause":
        return p._replace(state="paused")
    if action not in ("next", "skip"):
        raise ValueError("未知教程操作。")
    marks = p.marks + ("+" if action == "next" else "-")
    return p._replace(state="done" if len(marks) == len(ROUTES[p.route]) else p.state, marks=marks)


def _change(root, action, initial, version):
    path, python = _location(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS progress (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                state TEXT NOT NULL, route TEXT NOT NULL, marks TEXT NOT NULL, version INTEGER NOT NULL
            )
        """)
        db.execute("BEGIN IMMEDIATE")
        p = _row(db)
        if initial and p.state != "new":
            raise ValueError("教程已有进度，请勿重复初始化。")
        if action == "offered" and p.state != "new":
            return ""
        if version is not None and p.version != version:
            raise ValueError("另一条会话已经更新进度，请先查看 status。")
        after = _advance(p, action)
        if after != p or action == "restart":
            after = after._replace(version=p.version + 1)
            db.execute("INSERT OR REPLACE INTO progress VALUES (1,?,?,?,?)", after)
        if action == "offered" and not initial:
            return INVITE
        return after.report(python)


def demo(root):
    """Use the unmodified task CLI on disposable, synthetic files only."""
    _location(root)
    with tempfile.TemporaryDirectory(prefix="tutorial-") as folder:
        tmp = Path(folder)
        scripts = tmp / "scripts"
        scripts.mkdir()
        for name in ("desk.py", "taskboard.py", "lifecycle.py", "review.py", "selection.py"):
            shutil.copyfile(root / "scripts" / name, scripts / name)

        # The Windows embedded _pth points at the installed scripts even when
        # cwd changes. Only resolve project modules from the disposable copy.
        bootstrap = """
import runpy, sys
from pathlib import Path
sys.path[:] = ["scripts", *(p for p in sys.path if Path(p).name != "scripts")]
runpy.run_path("scripts/desk.py", run_name="__main__")
"""

        def run(*args):
            return subprocess.run(
                [sys.executable, "-I", "-S", "-X", "utf8", "-B", "-c", bootstrap, *args],
                cwd=tmp,
                capture_output=True,
                check=True,
                encoding="utf8",
                timeout=15,
            ).stdout.strip()

        run(
            "task",
            "S1",
            "--title",
            "检查两张书签",
            "--state",
            "next",
            "--step",
            "起草书签文案",
            "--evidence",
            "要求两行",
        )
        run("claim", "S1", "--owner", "作者", "--version", "1")
        draft = tmp / "书签.txt"
        draft.write_text("日出\n星河\n", encoding="utf8")
        run(
            "handoff",
            "S1",
            "--owner",
            "作者",
            "--to",
            "校对",
            "--version",
            "2",
            "--step",
            "检查行数",
            "--evidence",
            "书签.txt",
        )
        if len(draft.read_text(encoding="utf8").splitlines()) != 2:
            raise ValueError("演示草稿与要求不符。")
        run(
            "task",
            "S1",
            "--owner",
            "校对",
            "--version",
            "3",
            "--state",
            "done",
            "--step",
            "已验收",
            "--evidence",
            "文件共两行",
        )
        run("verify")
        return "临时演示，两个角色由脚本模拟。以下记录不会写入你的工作台。\n" + run("timeline", "S1")


def main():
    parser = argparse.ArgumentParser(description="单项目助理新手教程。教程进度与实际配置独立。")
    parser.add_argument("action", choices=COMMANDS, nargs="?", default="status")
    parser.add_argument("--version", type=int, help="仅在进度版本匹配时更新")
    parser.add_argument("--initial", action="store_true", help="供安装器首次写入选择")
    args = parser.parse_args()
    if args.initial and args.action not in INITIAL:
        parser.error("--initial 只能配合首次选择使用。")
    try:
        if args.action == "status":
            path, python = _location(ROOT)
            result = _read(path).report(python)
        elif args.action == "demo":
            result = demo(ROOT)
        else:
            result = _change(ROOT, args.action, args.initial, args.version)
        if result:
            print(result)
    except (OSError, sqlite3.Error, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"教程操作未完成。{exc}\n")


if __name__ == "__main__":
    main()
