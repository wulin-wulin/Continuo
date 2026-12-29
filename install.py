"""Install an isolated single-project assistant. No global config or network access."""

import argparse
import os
import re
import sqlite3
import stat
import subprocess
import sys
import tempfile
import time
import zipfile
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "scripts"))
import configure as config
import embedded

VERSION = (ROOT / "VERSION").read_text(encoding="utf-8-sig").strip()

IGNORE = b"# Private workspace. Share only the distribution archive.\n*\n"


def checked_path(value):
    """Resolve a literal destination, failing closed on links, junctions and device names."""
    path = Path(os.path.abspath(value.expanduser()))
    config.require(not path.anchor.startswith("\\\\"), "请选择本机目录。")
    for part in (*reversed(path.parents), path):
        if os.name == "nt" and part.name:
            config.require(
                ":" not in part.name
                and not part.name.endswith((".", " "))
                and not re.match(r"(?i)^(?:con|nul|prn|aux|com[1-9]|lpt[1-9])(?:\.|$)", part.name),
                "请使用普通 Windows 文件名。",
            )
        try:
            info = part.lstat()
        except FileNotFoundError:
            break
        config.require(
            not stat.S_ISLNK(info.st_mode)
            and not (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT),
            "请直接选择本机目录，不使用链接或重定向路径。",
        )
    return path.resolve()


def version_key(value):
    """Compare release triples numerically and order pre-releases before their release."""
    match = re.fullmatch(r"([0-9]+)\.([0-9]+)\.([0-9]+)(?:-([0-9A-Za-z.-]+))?", value)
    config.require(match is not None, "版本标识无效，未升级。")
    pre = match[4]
    parts = tuple((0, int(v)) if v.isdecimal() else (1, v) for v in pre.split(".")) if pre else ()
    return (int(match[1]), int(match[2]), int(match[3]), pre is None, parts)


def backup_database(root, stage, name):
    """Read a committed SQLite snapshot, including WAL pages. Do not copy live journals."""
    path = config.local(root, name)
    for suffix in ("-journal", "-wal", "-shm"):
        config.local(root, name + suffix)
    target = stage / name
    target.parent.mkdir(parents=True, exist_ok=True)
    start = time.monotonic()

    def progress(status, remaining, total):
        if status in (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED):
            config.require(time.monotonic() - start < 10, "数据库繁忙，请停止写入后重试。")

    with (
        closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1)) as db,
        closing(sqlite3.connect(target)) as snapshot,
    ):
        db.backup(snapshot, pages=256, progress=progress, sleep=0.1)
        snapshot.execute("PRAGMA journal_mode=DELETE")
        # Restoring the same location must not make an old cleanup preview valid again.
        if (
            name == "memory/desk.sqlite3"
            and snapshot.execute(
                "SELECT 1 FROM sqlite_schema WHERE type='table' AND name='memory_reviews'"
            ).fetchone()
        ):
            with snapshot:
                snapshot.execute("PRAGMA secure_delete=ON")
                snapshot.execute("DELETE FROM memory_reviews")
        config.require(snapshot.execute("PRAGMA quick_check").fetchone() == ("ok",), "备份校验失败。")


def backup(root, requested, before):
    """Save the old managed program plus its private state. Never crawl an entire workspace."""
    import desk

    output = checked_path(requested)
    config.require(
        output.suffix.lower() == ".zip"
        and output.parent.is_dir()
        and not output.is_relative_to(root)
        and not output.exists(),
        "请在工作区以外的现有目录中指定新的 .zip 文件，不覆盖旧备份。",
    )
    config.require(
        not any((p / config.MARKER).is_file() for p in output.parents),
        "请将备份保存在助理工作区以外的私有目录。",
    )
    with tempfile.TemporaryDirectory(prefix=".continuo-backup-", dir=output.parent) as tmp:
        stage = Path(tmp)
        # Never package arbitrary .gitignore contents, unrelated files, receipts or pending turns.
        selected = ["PROJECT.md", "PROFILE.md", "NOW.md", "memory/INDEX.md"]
        databases = ["memory/desk.sqlite3"]
        if config.local(root, "memory/tutorial.sqlite3").exists():
            databases.append("memory/tutorial.sqlite3")
        for name in databases:
            backup_database(root, stage, name)
        with closing(sqlite3.connect(stage / databases[0])) as db:
            for (key,) in db.execute("SELECT id FROM records WHERE body IS NOT NULL"):
                selected.append("memory/records/" + desk.ident(key) + ".md")
        for name in selected:
            config.write_file(stage / name, config.local(root, name).read_bytes())
        files = {**before, ".gitignore": IGNORE}
        if config.local(root, "memory/auto.paused").exists():
            files["memory/auto.paused"] = b""
        # Verify the same frozen database and Markdown projections that will be archived.
        config.run_script(stage, "desk", "verify")
        if len(databases) > 1:
            config.write_file(stage / config.MARKER, before[config.MARKER])
            config.run_script(stage, "tutorial", "status")
        # Use exclusive creation and keep the descriptor open during verification.
        with open(output, "x+b", opener=lambda name, flags: os.open(name, flags, 0o600)) as dest:
            try:
                with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED) as z:
                    for name, body in files.items():
                        z.writestr(name, body)
                    for name in databases + selected:
                        z.write(stage / name, name)
                dest.flush()
                os.fsync(dest.fileno())
                with zipfile.ZipFile(dest) as z:
                    config.require(z.testzip() is None, "备份文件校验未通过。")
            except BaseException:
                dest.close()
                output.unlink(missing_ok=True)
                raise
    print("升级前的本地明文备份已校验，请妥善保管。", output)


def managed(root, auto, use_embedded=False):
    files = {name: (ROOT / source).read_bytes() for name, source in config.MANAGED.items()}
    if use_embedded:
        files = {name: embedded.instructions(name, data) for name, data in files.items()}
    return config.prepare(
        root, VERSION, files, auto, runtime=embedded.IDENTITY if use_embedded else None
    )


def fresh(root, args):
    config.require(
        not root.exists() or (root.is_dir() and not any(root.iterdir())),
        "目标目录非空，未写入。请选择新目录。已有助理工作区可使用 --upgrade。",
    )
    name = (args.name or root.name).strip()
    goal = (args.goal or "待确认，首次对话时了解要交付的成果。").strip()
    for text, limit in ((name, 80), (goal, 240)):
        config.require(
            text and len(text) <= limit and text.isprintable(),
            "名称及目标需为非空单行文本，分别限 80 和 240 字。",
        )
    files = managed(root, bool(args.auto_memory), bool(args.runtime_files))
    files.update(args.runtime_files)
    files["PROJECT.md"] = (
        (ROOT / "templates/PROJECT.md").read_text(encoding="utf8").format(name=name, goal=goal).encode()
    )
    files["PROFILE.md"] = (ROOT / "templates/PROFILE.md").read_bytes()
    files[".gitignore"] = IGNORE
    root.parent.mkdir(parents=True, exist_ok=True)
    # Prepare and verify away from the destination. A failed install leaves no partial workspace.
    with tempfile.TemporaryDirectory(prefix=".project-install-", dir=root.parent) as tmp:
        stage = Path(tmp) / "workspace"
        for name, data in files.items():
            config.write_file(stage / name, data)
        config.run_script(stage, "desk", "rebuild")
        if args.tutorial:
            config.run_script(stage, "tutorial", "--initial", args.tutorial)
        config.run_script(stage, "desk", "verify")
        if args.runtime_files:
            config.require(*embedded.status(stage, {"runtime": embedded.IDENTITY}))
        if root.exists():
            root.rmdir()  # succeeds only for an empty directory
        stage.rename(root)
    return bool(args.auto_memory)


def upgrade(root, args):
    config.require(
        not (args.name or args.goal or args.tutorial),
        "升级保留项目资料和教程进度。请在工作区中单独调整。",
    )
    with config.changing(root, upgrading=True) as (old, before):
        auto = old["auto_memory"] if args.auto_memory is None else args.auto_memory
        config.require(
            version_key(old["version"]) <= version_key(VERSION),
            "工作区版本更新，请用对应或更高版本的安装包。",
        )
        config.require(
            not old.get("runtime") or args.runtime_files, "内置版工作区请使用 Continuo EXE 升级或修复。"
        )
        files = managed(root, auto, bool(args.runtime_files))
        binaries = {}
        if args.runtime_files:
            binaries = embedded.previous(root, args.runtime_files, owned=bool(old.get("runtime")))
        if args.backup_to is not None:
            backup(root, args.backup_to, before)
        # Runtime binaries are replaceable. Track them for rollback only, never in private backups.
        config.apply_changes(root, {**before, **binaries}, {**files, **args.runtime_files})
    return auto


def main():
    parser = argparse.ArgumentParser(description="在独立目录创建一个长期项目助理，不修改全局设置。")
    parser.add_argument("workspace", type=Path, help="工作区路径，新建时使用不存在或空的目录")
    parser.add_argument("--name", help="单个项目名称，默认目录名")
    parser.add_argument("--goal", help="期望交付的成果，也可在首次对话中说明")
    parser.add_argument(
        "--tutorial",
        choices=("full", "quick", "learn", "dismiss", "offered"),
        help="仅新建时传入用户已选择的教程模式，不会自动开启对话留档",
    )
    parser.add_argument(
        "--auto-memory",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="可选 Windows 对话留档 Hooks，需用户在客户端审阅启用",
    )
    parser.add_argument(
        "--upgrade", action="store_true", help="更新已安装的程序文件，保留数据，刷新 Hooks 路径"
    )
    parser.add_argument("--backup-to", type=Path, help="仅升级时可用，在工作区外新建私有明文 ZIP 备份")
    parser.add_argument("--embedded-runtime", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        config.require(sys.version_info >= (3, 11), "请使用 Python 3.11 或更高版本。")
        config.require(args.upgrade or args.backup_to is None, "--backup-to 仅可用于升级。")
        args.runtime_files = {}
        if args.embedded_runtime is not None:
            config.require(
                sys.platform == "win32" and sys.maxsize > 2**32, "内置版需要 64 位 Windows。"
            )
            args.runtime_files = embedded.bundle(checked_path(args.embedded_runtime))
        root = checked_path(args.workspace)
        config.require(
            root != root.parent
            and root != Path.home().resolve()
            and not any(part.casefold() in {".git", ".codex", ".agents"} for part in root.parts),
            "请为工作区选择独立的项目目录。",
        )
        config.require(
            not any((p / config.MARKER).is_file() for p in root.parents),
            "不能在已有助理工作区内嵌套安装。",
        )
        config.require(root != ROOT and not ROOT.is_relative_to(root), "请为助理创建单独的工作区。")
        auto = upgrade(root, args) if args.upgrade else fresh(root, args)
        print(f"Continuo {VERSION} 已{'更新' if args.upgrade else '创建'}并核验。")
        print("请在 Codex 中打开", root)
        print("先介绍项目目标，或直接说“接着上次的进度”。")
        if auto:
            print("已生成项目 Hooks。请检查命令和脚本，再在客户端审阅启用。入库原话为本地明文。")
        else:
            print("摘要模式。仅保存项目资料、任务和整理的记忆，不自动捕获对话。")
    except (
        ValueError,
        OSError,
        RuntimeError,
        subprocess.SubprocessError,
        sqlite3.Error,
        zipfile.BadZipFile,
        zipfile.LargeZipFile,
    ) as err:
        parser.exit(1, f"安装未完成。{err}\n")


if __name__ == "__main__":
    main()
