"""Test the source distribution with synthetic private files alongside the build inputs."""

import hashlib
import shutil
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
try:
    from tools import source_release as release
finally:
    sys.path.pop(0)


class SourceReleaseTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        for name in release.package.FILES + release.EXTRA:
            target = self.root / name
            target.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(ROOT / name, target)

    def test_snapshot_is_complete_rebuildable_and_private(self):
        for name in [
            "workspaces/demo/PROJECT.md",
            ".validation/trial.md",
            ".git/config",
            "tests/test_private.py",
            "design/draft.png",
            "assets/other.png",
            ".env",
            "dist/backup.zip",
        ]:
            target = self.root / name
            target.parent.mkdir(exist_ok=True, parents=True)
            target.write_bytes(b"private sample")
        source, digest = release.build(self.root)
        first = source.read_bytes()
        self.assertEqual(hashlib.sha256(first).hexdigest(), digest.read_text().split()[0])
        with zipfile.ZipFile(source) as z:
            self.assertEqual(
                set(z.namelist()), {"Continuo/" + p for p in release.package.FILES + release.EXTRA}
            )
            dest = self.root / "test-build"
            z.extractall(dest)
        root = dest / "Continuo"
        self.assertEqual(release.build(root)[0].read_bytes(), first)
        self.assertEqual(
            release.package.build(root)[0].read_bytes(),
            release.package.build(self.root)[0].read_bytes(),
        )

    def test_unexpected_private_reference_stops_source_packaging(self):
        file = self.root / "CONTRIBUTING.md"
        file.write_text("H-" + "a" * 20, encoding="utf8")
        with self.assertRaises(release.package.ReleaseError):
            release.build(self.root)
        self.assertFalse((self.root / "dist").exists())
