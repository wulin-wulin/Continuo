"""Build the single-file WPF workspace installer using the Windows .NET Framework compiler."""

import hashlib
import os
import re
import subprocess
import tempfile
from pathlib import Path

if __package__:
    from . import fetch_runtime, package
else:
    import fetch_runtime
    import package

ROOT = Path(__file__).resolve().parents[1]
SOURCES = (
    "windows/Engine.cs",
    "windows/CodexDesktop.cs",
    "windows/WorkspaceLocations.cs",
    "windows/Setup.cs",
    "windows/Setup.xaml",
    "windows/app.manifest",
)
BRANDING = ("assets/continuo.ico", "assets/continuo.png")
REFERENCES = (
    "System.Xaml",
    "System.Windows.Forms",
    "System.IO.Compression",
    "WPF/WindowsBase",
    "WPF/PresentationFramework",
    "WPF/PresentationCore",
)


def compiler():
    base = Path(os.environ["SystemRoot"]) / "Microsoft.NET"
    for framework in ("Framework64", "Framework"):
        candidate = base / framework / "v4.0.30319" / "csc.exe"
        if candidate.is_file():
            return candidate
    raise RuntimeError("未找到 Windows .NET Framework 的 csc.exe。")


def compile_cs(args, cwd):
    csc = compiler()
    refs = ["/reference:" + str(csc.parent / (name + ".dll")) for name in REFERENCES]
    subprocess.run(
        [
            str(csc),
            "/nologo",
            "/codepage:65001",
            "/langversion:5",
            "/warnaserror+",
            "/optimize+",
            *refs,
            *args,
        ],
        cwd=cwd,
        check=True,
    )


def build(root=ROOT):
    root = Path(root).resolve(strict=True)
    if os.name != "nt":
        raise RuntimeError("图形安装器需要在 Windows 上构建。")
    runtime = fetch_runtime.read(root)
    version, _ = package.collect(root)
    if not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise RuntimeError("Windows 版本号请使用三段数字。")
    for f in SOURCES + BRANDING:
        package.check_path(root, f)
    archive, checksum = package.build(root)
    dist = archive.parent
    name = f"Continuo-Setup-{version}.exe"
    targets = (dist / name, dist / (name + ".sha256"))
    for output in targets:
        if output.exists() or output.is_symlink():
            package.check_path(root, output.relative_to(root))
    with tempfile.TemporaryDirectory(dir=dist) as folder:
        stage = Path(folder)
        (stage / "Version.cs").write_text(
            'using System.Reflection;\n[assembly: AssemblyProduct("Continuo")]\n'
            '[assembly: AssemblyTitle("Continuo 工作区助手")]\n'
            f'[assembly: AssemblyVersion("{version}.0")]\n'
            f'[assembly: AssemblyFileVersion("{version}.0")]\n',
            encoding="utf-8-sig",
        )
        # Use relative compiler arguments. No workspace or build machine path in the output.
        for src in SOURCES + BRANDING:
            (stage / Path(src).name).write_bytes((root / src).read_bytes())
        (stage / "Python.zip").write_bytes(runtime)
        (stage / "Python.sha256").write_bytes(f"{fetch_runtime.DIGEST}  Python.zip\n".encode("ascii"))
        (stage / "Payload.zip").write_bytes(archive.read_bytes())
        (stage / "Payload.sha256").write_bytes(checksum.read_bytes())
        if (
            hashlib.sha256((stage / "Payload.zip").read_bytes()).hexdigest()
            != (stage / "Payload.sha256").read_text(encoding="ascii").split()[0]
        ):
            raise RuntimeError("安装包校验失败，请重新构建。")
        compile_cs(
            [
                "/target:winexe",
                "/platform:anycpu",
                "/win32manifest:app.manifest",
                "/win32icon:continuo.ico",
                "/resource:Payload.zip,Payload.zip",
                "/resource:Payload.sha256,Payload.sha256",
                "/resource:Python.zip,Python.zip",
                "/resource:Python.sha256,Python.sha256",
                "/resource:Setup.xaml,Setup.xaml",
                "/resource:continuo.png,Brand.png",
                "/out:" + name,
                "Engine.cs",
                "CodexDesktop.cs",
                "WorkspaceLocations.cs",
                "Setup.cs",
                "Version.cs",
            ],
            stage,
        )
        digest = hashlib.sha256((stage / name).read_bytes()).hexdigest()
        (stage / targets[1].name).write_bytes(f"{digest}  {name}\n".encode("ascii"))
        for dst in targets:
            (stage / dst.name).replace(dst)
    return (*targets, archive, checksum)


if __name__ == "__main__":
    try:
        for file in build():
            print(file.relative_to(ROOT))
    except (package.ReleaseError, OSError, RuntimeError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"构建失败。{error}") from None
