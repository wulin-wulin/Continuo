import hashlib
import importlib.util
import os
import posixpath
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "package.py"
SPEC = importlib.util.spec_from_file_location("release", SCRIPT)
release = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(release)


class PackageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "源码 1"
        for name in release.FILES:
            text = "0.1.0-beta.1\n" if name == "VERSION" else f"# 通用示例 {name}\n"
            self.write(name, text)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(text.encode("utf-8"))
        return path

    def check_page_links(self, zipped, page, expected):
        markdown = zipped.read("Project-Assistant/" + page).decode("utf-8")
        refs = re.findall(r'(?:src(?:set)?="|href="|\]\()([^"#)]+)', markdown)
        targets = {
            posixpath.normpath(posixpath.join(posixpath.dirname(page), ref))
            for ref in refs
            if "://" not in ref
        }
        self.assertIn("assets/continuo-banner.svg", targets)
        if page.startswith("docs/quick-start"):
            visible = markdown.partition("<details>")[0]
            self.assertIn("> [!IMPORTANT]", visible)
            self.assertIn("→ Hooks", visible)
            self.assertIn("](hooks.md)", visible)
        buttons = [name for name in targets if name.startswith("assets/nav-")]
        self.assertEqual(len(buttons), 6, page)
        self.assertEqual(sum("-current" in name for name in buttons), 2, page)
        for link in expected:
            self.assertIn(link, targets, page)
        for target in targets:
            self.assertEqual(
                zipped.read("Project-Assistant/" + target),
                (self.root / target).read_bytes(),
            )

    def test_real_release_installs_from_unpacked_bytes(self):
        for name in release.FILES:
            (self.root / name).write_bytes((SCRIPT.parents[1] / name).read_bytes())
        archive, _ = release.build(self.root)
        dest = self.root.parent / "解压 目录"
        with zipfile.ZipFile(archive) as zipped:
            pages = ("README", "docs/quick-start", "docs/demo")
            for base in pages:
                for ext, alt in ((".md", ".en.md"), (".en.md", ".md")):
                    links = [other + ext for other in pages if other != base]
                    self.check_page_links(zipped, base + ext, links + [base + alt])
            zipped.extractall(dest)
        root = dest / "Project-Assistant"
        self.assertTrue((root / "AGENTS.md").is_file())
        self.assertFalse((root / ".project-assistant.json").exists())
        self.assertFalse((root / "memory").exists())
        installed = dest / "小册子"
        for cwd, args in [
            (root, ["scripts/doctor.py", "--startup"]),
            (root, ["install.py", str(installed), "--name", "展览手册"]),
            (installed, ["scripts/doctor.py", "--startup"]),
            (installed, ["scripts/desk.py", "verify"]),
            (installed, ["scripts/desk.py", "brief"]),
        ]:
            out = subprocess.run(
                [sys.executable, "-E", "-S", "-X", "utf8", "-B", *args],
                cwd=cwd,
                check=True,
                capture_output=True,
                encoding="utf8",
                timeout=30,
            )
        self.assertIn("展览手册", out.stdout)
        self.assertIn("未完成 0 项", out.stdout)
        self.assertFalse((installed / ".codex/hooks.json").exists())
        for name in (
            "docs/hooks.md",
            "docs/memory.md",
            "scripts/lifecycle.py",
            "scripts/selection.py",
            "scripts/review.py",
        ):
            self.assertEqual((installed / name).read_bytes(), (root / name).read_bytes())

    def test_allowlist_checksum_and_reproducible_archive(self):
        for name in (
            ".git/config",
            ".env",
            "memory/desk.sqlite3",
            "memory/tutorial.sqlite3",
            "memory/hooks-guided",
            "memory/hooks-guide-reply-v1",
            "memory/INDEX.md",
            "memory/records/NOTE1.md",
            "memory/review.json",
            ".project-assistant.json",
            "memory/hook-receipts.json",
            ".setup-invited",
            "workspaces/demo/PROJECT.md",
            "PROFILE.md",
            "scripts/custom.py",
            "scripts/__pycache__/a.pyc",
            "templates/notes.md",
            ".codex/hooks.json",
            "docs/notes.md",
            "tests/secret.py",
            "tools/package.py",
        ):
            self.write(name, "private-content")
        archive, checksum = release.build(self.root)
        self.assertEqual(archive.name, "Project-Assistant-0.1.0-beta.1.zip")
        self.assertEqual(checksum.name, archive.name + ".sha256")
        raw = archive.read_bytes()
        self.assertEqual(
            checksum.read_bytes(), f"{hashlib.sha256(raw).hexdigest()}  {archive.name}\n".encode()
        )
        with zipfile.ZipFile(archive) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(len(z.infolist()), 66)
            for name in release.FILES:
                content = z.read(f"Project-Assistant/{name}")
                self.assertEqual(content, (self.root / name).read_bytes())
                self.assertNotIn(b"private-content", content)
        os.utime(self.root / "README.md", (1_000_000_000, 1_000_000_000))
        self.assertEqual(release.build(self.root)[0].read_bytes(), raw)

    def test_cli_check_is_read_only_and_does_not_leak_matches(self):
        cli = self.write("tools/package.py", SCRIPT.read_text(encoding="utf-8"))
        args = [sys.executable, "-X", "utf8", "-B", str(cli), "--check"]
        initial = subprocess.run(args, cwd=self.root.parent, check=False, capture_output=True)
        self.assertEqual(initial.returncode, 0, initial.stderr)
        self.assertFalse((self.root / "dist").exists())
        self.write("docs/guide.md", 'api_key = "do-not-print"')
        failed = subprocess.run(args, cwd=self.root.parent, check=False, capture_output=True)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn(b"docs/guide.md", failed.stderr)
        self.assertNotIn(b"do-not-print", failed.stdout + failed.stderr)

    def test_reject_private_content_and_keep_previous_artifacts(self):
        paths = release.build(self.root)
        before = [p.read_bytes() for p in paths]
        for text in (
            r"Z:\Case\p.py",
            "Z:/Case/p.py",
            "/".join(("", "home", "localuser", "work")),  # noqa: FLY002 - synthetic path for scan tests
            r"\\machine\share\a",
            "token = " + "t" * 24,
            "H-" + "f" * 20,
            "password: hidden",
            "Bearer abcdefghijkl",
            "sk-" + "z" * 32,
            "ssh://username:password@example.org",
            "-----BEGIN PRIVATE KEY-----",
            "a\x00b",
            "   ",
        ):
            with self.subTest(text=text):
                self.write("templates/PROJECT.md", text)
                with self.assertRaisesRegex(release.ReleaseError, "templates/PROJECT.md"):
                    release.build(self.root)
                self.assertEqual([p.read_bytes() for p in paths], before)

    def test_reject_invalid_or_missing_inputs(self):
        self.write("VERSION", "../../outside")
        with self.assertRaisesRegex(release.ReleaseError, "VERSION"):
            release.build(self.root)
        self.write("VERSION", "0.1.0\n")
        (self.root / "docs/tasks.md").unlink()
        with self.assertRaisesRegex(release.ReleaseError, "docs/tasks.md"):
            release.build(self.root)
        self.assertFalse((self.root / "dist").exists())

    def test_reject_hardlinked_file(self):
        outside = self.write("../private", "not for release")
        target = self.root / "install.py"
        target.unlink()
        target.hardlink_to(outside)
        with self.assertRaisesRegex(release.ReleaseError, "install.py"):
            release.build(self.root)

    def test_reject_redirected_directory(self):
        directory = self.root / "templates"
        outside = directory.rename(self.root.parent / "private")
        try:
            directory.symlink_to(outside, target_is_directory=True)
        except OSError:
            if os.name != "nt":
                raise
            # Ordinary Windows accounts can create junctions without symlink rights.
            subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-NonInteractive",
                    "-Command",
                    (
                        "New-Item -ItemType Junction -Path $env:LINK_DIR -Target $env:LINK_TO "
                        "-ErrorAction Stop | Out-Null"
                    ),
                ],
                check=True,
                env={**os.environ, "LINK_DIR": str(directory), "LINK_TO": str(outside)},
            )
        with self.assertRaisesRegex(release.ReleaseError, "templates/"):
            release.build(self.root)


if __name__ == "__main__":
    unittest.main()
