"""Pinned CPython for Continuo on Windows x64. No registry, PATH, site or network access."""

import hashlib
import io
import json
import re
import stat
import zipfile
from pathlib import Path

VERSION = "3.14.11"
FILENAME = "python-" + VERSION + "-embed-amd64.zip"
DIGEST = "52b9775fe08eb7344068fb2ea161482cd78fdccbbe921603271cd60aaaec5964"
# Hash of the sorted file digests after configuring the module search path.
TREE = "68defe32aea082ab7e226868a58b359a02c3cf6c18bda80a0d3a53fee1c1b1c6"
IDENTITY = {"distribution": "cpython-embed-amd64", "version": VERSION, "sha256": DIGEST}
DIRECTORY = ".continuo/python"
EXE = DIRECTORY + "/python.exe"
COMMAND = r".\.continuo\python\python.exe"
LIMIT = 32 * 1024 * 1024
PTH = b"python314.zip\r\n.\r\n../../scripts\r\n"


def _check(ok, reason):
    if not ok:
        raise ValueError(reason)


def _tree(hashes):
    text = json.dumps(hashes, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("ascii")).hexdigest()


def _local(path, *, directory=False):
    """Do not read or replace runtime files via links, junctions or device aliases."""
    info = path.lstat()
    _check(
        path.resolve() == path
        and not stat.S_ISLNK(info.st_mode)
        and not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        and (
            stat.S_ISDIR(info.st_mode)
            if directory
            else stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= LIMIT
        ),
        "内置运行环境中存在异常路径或文件，未覆盖。",
    )
    return info.st_size


def verified_archive(path):
    _local(path)
    raw = path.read_bytes()
    _check(
        hashlib.sha256(raw).hexdigest() == DIGEST, "内置 Python 压缩包校验失败，请重新获取完整安装器。"
    )
    return raw


def bundle(path):
    """The archive name on disk can vary. Only the release pinned above is accepted."""
    files = {}
    with zipfile.ZipFile(io.BytesIO(verified_archive(path))) as z:
        for item in z.infolist():
            _check(
                re.fullmatch(r"[A-Za-z0-9_.-]+", item.filename)
                and item.filename not in (".", "..")
                and item.filename not in files,
                "Python 包文件名异常。",
            )
            files[item.filename] = z.read(item)
    files["python314._pth"] = PTH
    _check(
        _tree({name: hashlib.sha256(data).hexdigest() for name, data in files.items()}) == TREE,
        "内置 Python 文件清单校验失败。",
    )
    return {DIRECTORY + "/" + name: body for name, body in files.items()}


def _contents(root):
    for folder in (root / ".continuo", root / DIRECTORY):
        try:
            _local(folder, directory=True)
        except FileNotFoundError:
            return
    total = 0
    for path in (root / DIRECTORY).iterdir():
        total += _local(path)
        _check(total <= LIMIT, "运行目录中存在额外数据，请核对文件。")
        yield path


def previous(root, new, *, owned):
    """A restored backup has a marker but no runtime. Restore missing owned files only."""
    result = {}
    for path in _contents(root):
        key = DIRECTORY + "/" + path.name
        _check(owned and key in new, "内置 Python 目录已被其他文件占用，未覆盖。")
        result[key] = path.read_bytes()
    return result


def status(root, meta):
    """Only read application files, never execute code from a workspace for diagnostics."""
    try:
        _check(meta.get("runtime") == IDENTITY, "工作区内置版本与安装器不一致。")
        hashes = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in _contents(Path(root))}
        _check(_tree(hashes) == TREE, "内置 Python 缺失或内容已变化。")
    except (ValueError, OSError):
        return False, "内置 Python 未通过校验。请用对应版本或更新的 Continuo EXE 升级工作区以修复。"
    return True, "内置 Python " + VERSION + " · Windows x64"


def instructions(name, data):
    """Adjust workspace examples only. Portable install.py invocations stay host-side."""
    if not name.endswith(".md") or name == "docs/runtime.md":
        return data
    text = data.decode("utf-8")
    text = re.sub(
        r"(?<![\w.\\])python -X utf8 -B (?=scripts/)", lambda _: COMMAND + " -X utf8 -B ", text
    )
    if name == "AGENTS.md":
        text = text.replace(
            "若找不到 python，尝试 python3 或 Windows 的 py -3，要求 Python 3.11+。",
            "只使用当前工作区内置的解释器。若它缺失，请用 Continuo EXE 的升级功能修复。",
        )
    if name.endswith("SKILL.md"):
        text = text.replace(
            "若机器以 python3 启动 Python，按实际命令替换。",
            "使用工作区自带的 Python，不依赖系统命令。",
        )
    return text.encode("utf-8")
