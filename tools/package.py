"""Build the offline installer from a fixed, reviewed list of text files."""

import argparse
import hashlib
import re
import stat
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = "Project-Assistant"
NAV_ASSETS = tuple(
    f"assets/nav-{page}{state}{size}{lang}.svg"
    for page in ("overview", "start", "demo")
    for state in ("", "-current")
    for size in ("", "-sm")
    for lang in ("", ".en")
)
FILES = (
    "VERSION",
    "AGENTS.md",
    "docs/runtime.md",
    "scripts/embedded.py",
    "docs/hooks.md",
    "docs/memory.md",
    "scripts/lifecycle.py",
    "scripts/review.py",
    "scripts/selection.py",
    "scripts/configure.py",
    "scripts/doctor.py",
    "scripts/receipts.py",
    "README.md",
    "README.en.md",
    "docs/quick-start.md",
    "docs/quick-start.en.md",
    "docs/demo.md",
    "docs/demo.en.md",
    "assets/continuo.svg",
    "assets/continuo-banner.svg",
    *NAV_ASSETS,
    "assets/mistport.zh.svg",
    "assets/mistport.en.svg",
    "assets/mistport-review.zh.svg",
    "assets/mistport-review.en.svg",
    "assets/mistport-log.svg",
    "assets/ops.svg",
    "assets/creator.svg",
    "assets/editing.svg",
    "assets/finance.svg",
    "assets/shipping.svg",
    "install.py",
    "docs/guide.md",
    "docs/tasks.md",
    "templates/AGENTS.md",
    "templates/PROFILE.md",
    "templates/PROJECT.md",
    "templates/SKILL.md",
    "scripts/auto_memory.py",
    "scripts/desk.py",
    "scripts/hooks.py",
    "scripts/stage_seal.py",
    "scripts/taskboard.py",
)

# Extra checks for accidental pastes in files that are allowed in the release.
# Never print offending lines or match text. These patterns are not a guarantee.
CHECKS = {
    "本机路径": re.compile(
        r"(?<![a-zA-Z0-9])[a-zA-Z]:[/\\]|\\\\[\w.-]+\\[\w$.-]+|"
        r"/(?:home|Users|root|mnt/[a-zA-Z])/[\w.-]+",
        re.IGNORECASE,
    ),
    "会话或留档编号": re.compile(
        r"\bH-[a-f\d]{20}\b|\b[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}\b", re.IGNORECASE
    ),
    "疑似凭据": re.compile(
        r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|"
        r"\b(?:gh[pousr]_|github_pat_|sk-|AKIA)[a-z0-9_-]{14,}|"
        r"\bbearer\s+[\w+./=-]{8,}|(?:https?|ssh)://[^/\s@]+:[^/\s@]+@|"
        r"(?:api[-_ ]?key|password|passwd|client_secret|access_token|refresh_token|"
        r"cookie|密码|口令|密钥)[\"']?\s*[:=：]\s*[\"']?[^\s\"']+|"
        r"(?:token|secret)[\"']?\s*[:=：]\s*(?:[\"'][^\s\"']{3,}|[\w+/=-]{12,})",
        re.IGNORECASE,
    ),
}


class ReleaseError(ValueError):
    pass


def check_path(root, name, *, directory=False):
    """Reject symlinks, Windows junctions and non-regular or shared files."""
    path = root
    for part in Path(name).parts:
        path /= part
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or (
            getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
        ):
            raise ReleaseError(f"{name} 含有链接或重解析点")
    if directory:
        valid = stat.S_ISDIR(info.st_mode)
    else:
        valid = stat.S_ISREG(info.st_mode) and info.st_nlink <= 1
    if not valid or not path.resolve(strict=True).is_relative_to(root):
        raise ReleaseError(f"{name} 类型或路径异常")
    return path


def collect(root):
    """Validate the same bytes that will go into the archive."""
    contents = {}
    root = Path(root).resolve(strict=True)
    for name in FILES:
        try:
            data = check_path(root, name).read_bytes()
            text = data.decode("utf-8-sig")
        except (OSError, UnicodeDecodeError):
            raise ReleaseError(f"{name} 缺失、不可读或非 UTF-8") from None
        if not text.strip() or "\x00" in text:
            raise ReleaseError(f"{name} 为空或含有二进制内容")
        for label, pattern in CHECKS.items():
            if pattern.search(text):
                raise ReleaseError(f"{name} 含有{label}，请检查后重试")
        contents[name] = data
    version = contents["VERSION"].decode("utf-8-sig").strip()
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[0-9a-zA-Z.-]+)?", version):
        raise ReleaseError("VERSION 应为三段版本号，例如 0.1.0")
    return version, contents


def build(root):
    root = Path(root).resolve(strict=True)
    version, contents = collect(root)
    (root / "dist").mkdir(exist_ok=True)
    out = check_path(root, "dist", directory=True)
    archive = out / f"{PROJECT}-{version}.zip"
    checksum = archive.with_suffix(".zip.sha256")
    for path in (archive, checksum):
        if path.exists() or path.is_symlink():
            check_path(root, path.relative_to(root))
    with tempfile.TemporaryDirectory(dir=out) as scratch:
        staged = Path(scratch) / archive.name
        with zipfile.ZipFile(staged, "w") as release:
            for name, data in contents.items():
                # ZipInfo uses a fixed 1980 timestamp instead of source mtimes.
                info = zipfile.ZipInfo(f"{PROJECT}/{name}")
                info.create_system = 3
                info.external_attr = (stat.S_IFREG | 0o644) << 16
                release.writestr(info, data, zipfile.ZIP_DEFLATED, compresslevel=9)
        digest = hashlib.sha256(staged.read_bytes()).hexdigest()
        sidecar = Path(scratch) / checksum.name
        sidecar.write_bytes(f"{digest}  {archive.name}\n".encode("ascii"))
        staged.replace(archive)
        sidecar.replace(checksum)
    return archive, checksum


def main():
    parser = argparse.ArgumentParser(description="从固定清单生成离线安装包及 SHA-256 校验文件")
    parser.add_argument("--check", action="store_true", help="仅检查清单中的源文件")
    args = parser.parse_args()
    try:
        if args.check:
            version, contents = collect(ROOT)
            print(f"已检查 {PROJECT} {version} 的 {len(contents)} 个文件")
        else:
            for path in build(ROOT):
                print(path.relative_to(ROOT))
    except ReleaseError as exc:
        parser.exit(1, f"打包失败：{exc}\n")
    except OSError:
        parser.exit(1, "打包失败，请检查 dist 目录及文件的写入权限。\n")


if __name__ == "__main__":
    main()
