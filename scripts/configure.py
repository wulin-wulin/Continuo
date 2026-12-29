"""Configure only this installed workspace. Never change client trust or user settings."""

import argparse
import contextlib
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MARKER = ".project-assistant.json"
HOOKS = ".codex/hooks.json"
PRODUCT = "project-assistant"
PRIVATE = ("PROJECT.md", "PROFILE.md", "memory/desk.sqlite3")
ORIGINAL = {
    "AGENTS.md": "templates/AGENTS.md",
    ".agents/skills/project-assistant/SKILL.md": "templates/SKILL.md",
    "README.md": "docs/guide.md",
    "docs/tasks.md": "docs/tasks.md",
    **{
        f"scripts/{name}.py": f"scripts/{name}.py"
        for name in ("auto_memory", "desk", "hooks", "stage_seal", "taskboard")
    },
}
V2 = {
    **ORIGINAL,
    "docs/tutorial.md": "docs/tutorial.md",
    **{
        f"scripts/{name}.py": f"scripts/{name}.py"
        for name in ("configure", "doctor", "receipts", "tutorial")
    },
}
V3 = {
    **V2,
    "docs/memory.md": "docs/memory.md",
    **{f"scripts/{name}.py": f"scripts/{name}.py" for name in ("lifecycle", "selection", "review")},
}
V5 = {
    **V3,
    "docs/runtime.md": "docs/runtime.md",
    "scripts/embedded.py": "scripts/embedded.py",
}
RETIRED = frozenset({"scripts/tutorial.py", "docs/tutorial.md"})
MANAGED = {
    **{name: source for name, source in V5.items() if name not in RETIRED},
    "docs/hooks.md": "docs/hooks.md",
}
LEGACY = {
    "0.1.0": frozenset(ORIGINAL),
    "0.2.0": frozenset(V2),
    "0.3.0": frozenset(V3),
    "0.4.0": frozenset(V3),
    "0.5.0": frozenset(V5),
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def encode_json(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode()


def fingerprint(data):
    return hashlib.sha256(data).hexdigest()


def hook_config(root, embedded=False):
    """Return the expected bytes. This is a read-only check even on unsupported hosts."""
    path = (root / "scripts" / "hooks.py").as_posix()
    require(
        not any(ch in path for ch in '"%$!\n\r\u201c\u201d\u201e' + chr(96)),
        "自动记忆工作区路径含有命令展开字符，请改用普通目录名。",
    )
    executable = "python"
    if embedded:
        from embedded import EXE

        # A leading quote denotes a string literal in PowerShell. Keep the drive prefix
        # outside the quotes so both PowerShell and cmd treat this as one command.
        program = (root / EXE).as_posix()
        require(program[1:3] == ":/", "自动记忆需要本机工作区的完整路径。")
        executable = f'{program[:3]}"{program[3:]}"'
    command = f'{executable} -X utf8 -B "{path}"'
    hooks = {}
    for event in ("SessionStart", "UserPromptSubmit", "Stop", "Interrupt"):
        entry = {
            "hooks": [{"type": "command", "command": command, "timeout": 10 if event == "Stop" else 5}]
        }
        if event == "SessionStart":
            entry["matcher"] = "^(startup|resume|compact|fork|clear)$"
        hooks[event] = [entry]
    return encode_json({"description": "本项目的启动简报与可选对话记忆，仅本机执行", "hooks": hooks})


def prepare(root, version, files, auto, *, runtime=None):
    """Finish a bundle of known program files. Never include user data."""
    if auto:
        require(sys.platform == "win32", "自动原话暂存需要 Windows 当前用户保护，请使用摘要模式。")
        files[HOOKS] = hook_config(root, embedded=bool(runtime))
    files[MARKER] = encode_json(
        {
            "product": PRODUCT,
            "version": version,
            "auto_memory": auto,
            **({"runtime": runtime} if runtime is not None else {}),
            "managed": {name: fingerprint(data) for name, data in files.items()},
        }
    )
    return files


def local(root, name):
    path = root / name
    require(path.resolve() == path and not path.is_symlink(), f"工作区内不支持重定向路径 {name}")
    if path.exists():
        require(path.is_file() and path.stat().st_nlink == 1, f"不是独立文件 {name}")
    return path


def write_file(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as handle:
            tmp = Path(handle.name)
            handle.write(data)
        tmp.replace(path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def run_desk(root, *args):
    # The workspace may contain unrelated Python modules. Load only this bundle's scripts.
    runner = (
        "import pathlib, sys\n"
        "sys.path.insert(0, sys.argv.pop(1))\n"
        "import desk\n"
        "desk.ROOT = pathlib.Path(sys.argv.pop(1))\n"
        "try: desk.main()\n"
        "except Exception as err: sys.exit(str(err))\n"
    )
    proc = subprocess.run(
        [
            sys.executable,
            "-I",
            "-S",
            "-X",
            "utf8",
            "-B",
            "-c",
            runner,
            str(ROOT / "scripts"),
            str(root),
            *args,
        ],
        cwd=ROOT,
        check=False,
        capture_output=True,
        encoding="utf-8",
        timeout=90,
    )
    require(proc.returncode == 0, f"desk 执行失败。{proc.stderr.strip()}")


@contextlib.contextmanager
def changing(root, *, upgrading=False):
    """Serialize installer/configuration changes with each other and pending Windows captures."""
    require(local(root, MARKER).is_file(), "目标不是已安装的助理工作区，未写入。")
    lock = local(root, ".upgrading")
    try:
        lock.touch(exist_ok=False)
    except FileExistsError:
        raise ValueError("正在更新工作区，请等更新结束再操作。") from None
    try:
        bundle = inspect_install(root, upgrading=upgrading)
        with contextlib.ExitStack() as stack:
            if sys.platform == "win32":
                # Imported from this tool's own scripts directory, never the target of an upgrade.
                from auto_memory import locked

                stack.enter_context(locked(root))
            pending = root / "memory" / "pending"
            require(
                pending.resolve() == pending and not any(pending.glob("H-*.json")),
                "还有对话等待配对。请在会话结束或中断后从工作区终端重试。",
            )
            yield bundle
    finally:
        lock.unlink(missing_ok=True)


def inspect_install(root, *, upgrading=False):
    """Trust only known filenames. Do not let a marker point operations at arbitrary files."""
    raw = local(root, MARKER).read_bytes()
    old = json.loads(raw)
    require(
        isinstance(old, dict)
        and old.get("product") == PRODUCT
        and isinstance(old.get("version"), str)
        and isinstance(old.get("managed"), dict)
        and isinstance(old.get("auto_memory"), bool),
        "工作区标识无效。",
    )
    names = set(old["managed"])
    if old["auto_memory"]:
        require(HOOKS in names, "工作区 Hooks 标识无效。")
        names.remove(HOOKS)
    require(
        names == set(MANAGED) or (upgrading and names == LEGACY.get(old["version"])),
        "工作区文件清单不兼容，未修改。",
    )
    if "runtime" in old:
        import embedded

        require(
            (names == set(MANAGED) or names == set(V5)) and old["runtime"] == embedded.IDENTITY,
            "工作区内置运行环境标识不兼容。",
        )
        if not upgrading:
            require(*embedded.status(root, old))
    for name in PRIVATE:
        require(local(root, name).is_file(), f"缺少 {name}，请检查工作区或备份。")
    before = {MARKER: raw}
    for name, digest in old["managed"].items():
        path = local(root, name)
        if name == HOOKS and not path.exists():
            continue  # Missing generated configuration can be restored from the expected template.
        require(path.is_file(), f"缺少安装时的文件 {name}，请核对备份。")
        data = path.read_bytes()
        require(fingerprint(data) == digest, f"发现本地修改 {name}，未覆盖。请先保存并合并修改。")
        before[name] = data
    return old, before


def apply_changes(root, before, files):
    """Write a managed bundle, with the manifest last. Roll back on verification failure."""
    changes = sorted((set(files) | set(before)) - {MARKER}) + [MARKER]
    touched = []
    new_folders = []
    if ".continuo/python/python.exe" in files:
        new_folders = [d for d in (root / ".continuo/python", root / ".continuo") if not d.exists()]
    try:
        for name in changes:
            if before.get(name) == files.get(name):
                continue
            path = local(root, name)
            current = path.read_bytes() if path.exists() else None
            require(current == before.get(name), f"发现其他文件或并发修改 {name}，未覆盖。")
            if name in files:
                write_file(path, files[name])
            else:
                # Retire only files from the fingerprint-checked old manifest. Their bytes
                # remain in before for rollback and in the optional pre-upgrade backup.
                require(name == HOOKS or name in RETIRED, "禁止移除项目文件。")
                path.unlink()
            touched.append(name)
        run_desk(root, "verify")
        if ".continuo/python/python.exe" in files:
            import embedded

            require(*embedded.status(root, json.loads(files[MARKER])))
    except BaseException:
        for name in reversed(touched):
            path = local(root, name)
            if name in before:
                write_file(path, before[name])
            else:
                path.unlink(missing_ok=True)
        for directory in new_folders:
            with contextlib.suppress(OSError):
                directory.rmdir()
        raise


def configure(action):
    require(action in ("enable", "disable", "repair"), "无效的配置操作。")
    root = ROOT
    require(Path.cwd().resolve() == root, "请在这个助理工作区的根目录执行本地配置。")
    with changing(root) as (old, before):
        if not old["auto_memory"]:
            require(not local(root, HOOKS).exists(), "存在其他来源的 Hooks，未修改。")
            require(action != "repair", "尚未配置自动记忆。请先明确选择是否开启。")
        auto = action != "disable"
        files = {name: before[name] for name in MANAGED}
        apply_changes(
            root, before, prepare(root, old["version"], files, auto, runtime=old.get("runtime"))
        )
    if auto:
        print("本工作区 Hooks 已配置。请审阅脚本与命令，在客户端启用后开启新对话验证。")
        print("配置命令本身不验证客户端触发或实际留档。入库资料以明文保存在此工作区。")
        if (root / "memory" / "auto.paused").exists():
            print("自动记忆仍处于暂停状态。")
    else:
        print("本工作区已使用摘要模式。已有记录和暂停设置均保留。")


def main():
    parser = argparse.ArgumentParser(
        description="在用户明确选择后更改本工作区自动记忆配置。不会替用户批准客户端 Hooks。"
    )
    parser.add_argument(
        "action", choices=("enable", "disable", "repair"), help="开启、关闭或修复托管配置"
    )
    args = parser.parse_args()
    try:
        configure(args.action)
    except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as err:
        parser.exit(1, f"配置未完成。{err}\n")


if __name__ == "__main__":
    main()
