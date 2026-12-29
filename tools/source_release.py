"""Build a clean repository snapshot without reading the local Git history or workspaces."""

import hashlib
import re
import tempfile
import zipfile
from pathlib import Path

if __package__:
    from . import build_windows, package
else:
    import build_windows
    import package

DEV = (
    ".gitattributes",
    ".gitignore",
    ".github/ISSUE_TEMPLATE/bug_report.md",
    ".github/ISSUE_TEMPLATE/feature_request.md",
    ".github/workflows/verify.yml",
    "assets/setup.png",
    "CHANGELOG.md",
    "CONTRIBUTING.md",
    "tools/build_windows.py",
    "tools/fetch_runtime.py",
    "tools/package.py",
    "tools/source_release.py",
    "tests/WindowsUI.cs",
    "tests/WindowsShell.cs",
    "tests/DeploymentTest.cs",
    "tests/ProjectsTest.cs",
    "tests/test_auto_policy.py",
    "tests/test_autoflow.py",
    "tests/test_configure.py",
    "tests/test_desk.py",
    "tests/test_doctor.py",
    "tests/test_embedded.py",
    "tests/test_hooks.py",
    "tests/test_install.py",
    "tests/test_integration.py",
    "tests/test_lifecycle.py",
    "tests/test_package.py",
    "tests/test_receipts.py",
    "tests/test_review.py",
    "tests/test_selection.py",
    "tests/test_source_release.py",
    "tests/test_stage_seal.py",
    "tests/test_taskboard.py",
    "tests/test_upgrade_safety.py",
    "tests/test_windows_desktop.py",
    "tests/test_windows_engine.py",
    "tests/test_windows_ui.py",
)
EXTRA = DEV + build_windows.SOURCES + build_windows.BRANDING
BINARY = ("assets/setup.png",) + build_windows.BRANDING
PRIVATE = re.compile(
    r"(?i)(?:[a-z]:[/\\](?:users|tasks|appdata|documents and settings)[/\\]|/(?:users|home)/[^/]+/|H-(?!0{20}\b)[a-f0-9]{20}\b|R-[a-f0-9]{32}\b)"
)


def collect(root):
    version, files = package.collect(root)
    for name in EXTRA:
        data = package.check_path(root, name).read_bytes()
        if name in BINARY:
            expected = b"\0\0\1\0" if name.endswith(".ico") else b"\x89PNG\r\n\x1a\n"
            if not data.startswith(expected):
                raise package.ReleaseError("图形文件格式不符 " + name)
        else:
            text = data.decode("utf-8-sig")
            if not text.strip() or "\0" in text or PRIVATE.search(text):
                raise package.ReleaseError("源码文件为空或含个人路径、记录编号，请检查 " + name)
        files[name] = data
    return version, files


def build(root):
    root = Path(root).resolve(strict=True)
    version, files = collect(root)
    (root / "dist").mkdir(exist_ok=True)
    directory = package.check_path(root, "dist", directory=True)
    archive = directory / f"Continuo-Source-{version}.zip"
    sidecar = archive.with_suffix(".zip.sha256")
    for file in (archive, sidecar):
        if file.exists() or file.is_symlink():
            package.check_path(root, file.relative_to(root))
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        staged = Path(tmp) / archive.name
        with zipfile.ZipFile(staged, "w") as z:
            for name, data in sorted(files.items()):
                info = zipfile.ZipInfo("Continuo/" + name)
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                z.writestr(info, data, zipfile.ZIP_DEFLATED, compresslevel=9)
        with zipfile.ZipFile(staged) as z:
            if z.testzip() is not None or len(z.infolist()) != len(files):
                raise package.ReleaseError("源码归档不完整。")
        digest = hashlib.sha256(staged.read_bytes()).hexdigest()
        companion = Path(tmp) / sidecar.name
        companion.write_bytes(f"{digest}  {archive.name}\n".encode("ascii"))
        staged.replace(archive)
        companion.replace(sidecar)
    return archive, sidecar


if __name__ == "__main__":
    try:
        for file in build(package.ROOT):
            print(file.relative_to(package.ROOT))
    except (ValueError, OSError) as e:
        raise SystemExit(f"源码打包未完成。{e}") from None
