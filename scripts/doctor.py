"""Local diagnostics. Nothing is installed, trusted, or recorded by a normal check."""

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MARKER = ".project-assistant.json"
# The old hooks-guided file only recorded a transient card. Preserve it and
# let eligible workspaces claim the persistent reply once across upgrades.
GUIDED = "memory/hooks-guide-reply-v1"
HOOK_GUIDE = (
    "**关键对话留档设置**\n\n"
    "请在 Codex 的「设置 → Hooks」审阅本项目的四条命令，只启用你信任的命令，"
    "再在同一工作区新开对话。[查看详细设置步骤](docs/hooks.md)"
)
HOOKS = ".codex/hooks.json"
SKILL = ".agents/skills/project-assistant/SKILL.md"
DAY = 86400
STALE = 14 * DAY
LABELS = {
    "python": "Python",
    "workspace": "工作区",
    "program": "程序",
    "skill": "项目技能",
    "database": "工作台",
    "hooks": "自动记忆",
    "project": "项目背景",
    "profile": "协作偏好",
}
TROUBLE = (
    OSError,
    ValueError,
    TypeError,
    KeyError,
    RuntimeError,
    sqlite3.Error,
    ImportError,
    SyntaxError,
)


def item(code, text, severity="ok"):
    return {"code": code, "text": text, "severity": severity}


def local(root, name):
    path = root / name
    if path.is_symlink() or path.resolve() != path:
        raise ValueError("重定向路径")
    return path


def matches(root, name, manifest):
    try:
        path = local(root, name)
        return (
            path.is_file()
            and path.stat().st_size < 2_000_000
            and hashlib.sha256(path.read_bytes()).hexdigest() == manifest.get(name)
        )
    except TROUBLE:
        return False


def details(root, name):
    try:
        path = local(root, name)
        with path.open(encoding="utf-8-sig") as f:
            text = f.read(8192).strip()
    except TROUBLE:
        return item("missing", f"请核对 {name} 和备份。", "error")
    if name == "PROJECT.md":
        filled = any(
            line.strip()
            and not line.startswith(
                ("#", "**完成标准**", "**现状**", "**资料与成果入口**", "仅记录适用于")
            )
            and not line.startswith("**目标**　待确认")
            for line in text.splitlines()
        )
    else:
        empty = {
            "# 协作偏好",
            "仅在这个项目中使用。首次合作时按用户表达补充，未知项留空。",
            "- 沟通与反馈",
            "- 希望助理主动处理的事项",
            "- 需要先确认的事项",
        }
        filled = any(line.strip() and line.strip() not in empty for line in text.splitlines())
    if filled:
        return item("present", f"{name} 有内容，按需核实。")
    return item("blank", "待了解，可在实际任务中补充。", "info")


def storage(root, *, startup):
    """Open an existing database only. A full check acquires and releases a write lock."""
    try:
        path = local(root, "memory/desk.sqlite3")
        if not path.is_file() or not path.stat().st_size or path.stat().st_nlink != 1:
            return item("missing", "未找到有效的独立记忆库。先核对目录与备份，切勿重建空库。", "error")
        access = "ro" if startup else "rw"
        with closing(sqlite3.connect(path.as_uri() + "?mode=" + access, uri=True, timeout=0.6)) as db:
            db.execute("BEGIN" if startup else "BEGIN IMMEDIATE")
            db.execute("SELECT id,body,sha,retired_by,captured FROM records LIMIT 0")
            db.execute("SELECT id,version,state,owner,step,evidence FROM tasks LIMIT 0")
            db.execute("SELECT id,version,action FROM task_history LIMIT 0")
            if not startup:
                if db.execute("PRAGMA quick_check(1)").fetchone() != ("ok",):
                    return item("broken", "数据库检查异常，停止写入并核对备份。", "error")
                db.execute("UPDATE tasks SET version=version WHERE 0")
            db.rollback()
        if not os.access(path, os.W_OK) or not os.access(path.parent, os.W_OK):
            return item("readonly", "当前目录或数据库缺少写权限。", "error")
        return item(
            "ok", "工作台可读。" if startup else "表结构、快速检查与写事务通过。未写入测试数据。"
        )
    except sqlite3.OperationalError as err:
        if getattr(err, "sqlite_errorcode", None) in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
            return item("busy", "工作台正忙，请稍后重试。", "warn")
        return item("unavailable", "工作台无法正常访问，请检查权限、表结构和备份。", "error")
    except TROUBLE:
        return item("broken", "记忆库或路径异常。先核对备份，暂停写入。", "error")


def event_health(events, now):
    """Lack of selected messages is normal. Only known failures and stale activity warn."""
    capture = events["capture"]
    failed = events["failure"]
    last = max(events["start"], events["submit"], events["stop"], capture, failed)
    if failed > capture and now - failed <= 7 * DAY:
        return item(
            "failed",
            "近期有明确留档未完成。先查原记录、工作区和 Hooks，再用无敏感信息的消息验证。",
            "warn",
        )
    if last and now - last > STALE:
        return item("stale", "超过 14 天没有钩子事件，可能只是未使用。请核对客户端和当前目录。", "warn")
    if events["stop"] and now - events["stop"] > STALE and events["submit"] > events["stop"]:
        return item(
            "stale", "有提交事件，但超过 14 天未收到结束回执。请核对客户端和 Stop 配置。", "warn"
        )
    if capture:
        age = int(max(0, now - capture) // DAY)
        return item(
            "verified",
            f"已核对本配置下的一组入库问答（{age} 天前）。当前客户端信任状态仍以客户端为准。",
        )
    if last:
        return item(
            "triggered", "已收到钩子事件，尚无可核验的入库问答。可自选无敏感内容的测试。", "info"
        )
    return item(
        "configured", "已配置，尚无事件回执。请在客户端审阅项目 Hooks，开启新对话后核实。", "info"
    )


def hooks(root, meta, result):
    managed = meta["managed"]
    try:
        path = local(root, HOOKS)
        if not meta["auto_memory"]:
            if path.exists():
                return item("custom", "发现其他来源的 Hooks，请先人工核对。不会自动覆盖。", "warn")
            if sys.platform != "win32":
                return item("unsupported", "可用摘要和任务，自动原话留档目前仅支持 Windows。", "info")
            return item(
                "off", "摘要模式。Windows 可选装 Hooks，只留选中的关键问答原文，需另行同意。", "info"
            )
        bundled = bool(meta.get("runtime"))
        if bundled and result["checks"]["python"]["severity"] == "error":
            return item("launcher", "内置 Python 检查未通过。请先修复运行环境，再检查 Hooks。", "error")
        launcher = r".\.continuo\python\python.exe" if bundled else "python"
        repair = f"{launcher} -X utf8 -B scripts/configure.py repair"
        if not path.is_file():
            return item("missing", f"托管配置丢失。核对后可用 {repair}。", "error")
        if not matches(root, HOOKS, managed):
            return item("changed", "Hooks 文件与安装记录不符。先核对修改，不要覆盖或直接信任。", "warn")
        import configure

        if path.read_bytes() != configure.hook_config(root, embedded=bundled):
            return item("relocated", f"命令路径或模板已变，确认后可用 {repair} 刷新。", "warn")
        if sys.platform != "win32":
            return item("unsupported", "自动留档需要 Windows。建议切换到摘要模式。", "warn")
        if not bundled and not shutil.which("python"):
            return item(
                "launcher",
                "当前环境找不到 python，Hooks 无法启动。可用 Continuo EXE 升级工作区，改用内置 Python。",
                "warn",
            )
        if any(
            not matches(root, "scripts/" + name + ".py", managed)
            for name in ("hooks", "auto_memory", "stage_seal", "receipts", "desk", "taskboard")
        ):
            return item("changed", "钩子相关脚本不完整或被改动，请先核对来源。", "warn")
        import receipts

        events = receipts.snapshot(root)
        result["events"] = events
        if local(root, "memory/auto.paused").exists():
            return item("paused", "自动留档已暂停。保留此设置，仍可按需主动标记。", "info")
        return event_health(events, time.time())
    except TROUBLE:
        return item("broken", "无法验证本地 Hooks，先检查配置路径和受管脚本。", "error")


def check(root, *, startup=False):
    checks = {}
    report = {"kind": "unknown", "checks": checks}
    if sys.version_info < (3, 11):  # noqa: UP036 - explain the minimum to first-time users
        checks["python"] = item("old", "需要 Python 3.11 或更高版本。", "error")
        return report
    checks["python"] = item("ok", sys.version.split()[0])
    try:
        marker = local(root, MARKER)
        if not marker.exists():
            if (root / "install.py").is_file() and (root / "templates/AGENTS.md").is_file():
                report["kind"] = "installer"
                checks["workspace"] = item(
                    "installer", "当前是发行包目录。创建独立工作区后再配置项目技能和 Hooks。", "info"
                )
                return report
            raise ValueError
        meta = json.loads(marker.read_bytes())
        if (
            not isinstance(meta, dict)
            or meta.get("product") != "project-assistant"
            or not isinstance(meta.get("managed"), dict)
            or not isinstance(meta.get("auto_memory"), bool)
        ):
            raise ValueError
    except TROUBLE:
        checks["workspace"] = item(
            "invalid", "没有有效的工作区标识。核对打开的目录和备份，不要覆盖安装。", "error"
        )
        return report
    report["kind"] = "workspace"
    version = meta.get("version", "")
    label = (
        ("Continuo " + version)
        if isinstance(version, str)
        and len(version) < 26
        and all(c in "0123456789.-" for c in version)
        and version
        else "独立工作区"
    )
    checks["workspace"] = item("installed", label + " 已初始化。")
    files = meta["managed"]
    required = [
        "AGENTS.md",
        "scripts/desk.py",
        "scripts/taskboard.py",
        "scripts/configure.py",
        "scripts/doctor.py",
        "docs/hooks.md",
        "docs/memory.md",
        "scripts/lifecycle.py",
        "scripts/review.py",
        "scripts/selection.py",
    ]
    if meta.get("runtime"):
        required.append("scripts/embedded.py")
        try:
            if not matches(root, "scripts/embedded.py", files):
                raise ValueError
            import embedded

            ok, message = embedded.status(root, meta)
            checks["python"] = item("ok", message) if ok else item("runtime", message, "error")
        except TROUBLE:
            checks["python"] = item(
                "runtime", "无法检查内置 Python。请核对备份和 Continuo Windows 安装包。", "error"
            )
    damaged = [name for name in required if not matches(root, name, files)]
    checks["program"] = (
        item("modified", "请核对受管文件 " + "、".join(damaged) + "。", "warn")
        if damaged
        else item("ok", "工作区程序文件齐全。")
    )
    checks["skill"] = (
        item("installed", "技能文件与安装记录一致，加载状态需在客户端核实。")
        if matches(root, SKILL, files)
        else item("missing", "技能文件缺失或已更改。先检查备份与安装清单。", "warn")
    )
    checks["database"] = storage(root, startup=startup)
    checks["hooks"] = hooks(root, meta, report)
    checks["project"] = details(root, "PROJECT.md")
    checks["profile"] = details(root, "PROFILE.md")
    if startup and guide_available(root, report):
        launcher = r".\.continuo\python\python.exe" if meta.get("runtime") else "python"
        report["hint"] = (
            "仅主会话准备答复用户时执行 "
            f"{launcher} -X utf8 -B scripts/doctor.py --hook-guide，"
            "有输出时先正常回答用户，再将指引单独附在同一条最终回复末尾，即使用户只说了「你好」。"
            "只提示一次，不用临时卡片，不等待确认。"
        )
    return report


def guide_available(root, report):
    """Use current managed configuration and event evidence, never infer client trust."""
    checks = report["checks"]
    if report["kind"] != "workspace" or checks["hooks"]["code"] != "configured":
        return False
    if any(checks[key]["severity"] in {"error", "warn"} for key in checks):
        return False
    try:
        return not local(root, GUIDED).exists() and not local(root, ".upgrading").exists()
    except TROUBLE:
        return False


def claim_guide(root, report):
    """Only a real reply claims the hint. Concurrent sessions can claim it at most once."""
    if not guide_available(root, report):
        return
    try:
        local(root, GUIDED).touch(exist_ok=False)
    except FileExistsError:
        return
    except (ValueError, OSError) as exc:
        raise SystemExit("未能记录提示状态，请检查工作区写入权限。") from exc
    print(HOOK_GUIDE)


def display(report, *, startup=False):
    checks = report["checks"]
    if not startup or report["kind"] != "workspace":
        for name, part in checks.items():
            print(f"{LABELS[name]}　{part['text']}")
        if "events" in report:
            seen = [k for k in ("start", "submit", "stop") if report["events"][k]]
            if seen:
                print("本配置曾收到　" + " / ".join(seen))
        return
    for key, part in checks.items():
        if part["severity"] in ("error", "warn"):
            print(f"{LABELS[key]}　{part['text']}")
    if report.get("hint"):
        print(report["hint"])
    if checks["database"]["code"] == "ok":
        try:
            import desk

            with desk.connect() as db:
                print(desk.brief(db))
        except TROUBLE:
            print("工作台简报读取失败，请检查数据库与项目文件。", file=sys.stderr)
            raise SystemExit(1)


def main():
    parser = argparse.ArgumentParser(description="本项目的环境检查和启动简报。不会自动启用 Hooks。")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--startup", action="store_true", help="轻量检查与简报")
    group.add_argument("--json", action="store_true", help="只输出诊断状态，不包含项目正文")
    group.add_argument(
        "--hook-guide", action="store_true", help="仅首次答复时领取本工作区的 Hooks 审阅说明"
    )
    args = parser.parse_args()
    report = check(ROOT, startup=args.startup or args.hook_guide)
    if args.hook_guide:
        claim_guide(ROOT, report)
        return
    if args.json:
        print(json.dumps(report, ensure_ascii=False))
    else:
        display(report, startup=args.startup)
    if any(p["severity"] == "error" for p in report["checks"].values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
