"""Exercise the public installer, installed CLI and generated hook commands."""

import hashlib
import json
import os
import re
import sqlite3
import subprocess
import sys
import unittest
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

INSTALLER = Path(__file__).resolve().parents[1] / "install.py"
PYTHON = [sys.executable, "-X", "utf8", "-B"]
V5_FILES = ("docs/runtime.md", "scripts/embedded.py")
V3_FILES = ("docs/memory.md", "scripts/lifecycle.py", "scripts/selection.py", "scripts/review.py")
V2_FILES = (
    "scripts/configure.py",
    "scripts/receipts.py",
    "scripts/doctor.py",
)
RETIRED = ("scripts/tutorial.py", "docs/tutorial.md")


class InstallTests(unittest.TestCase):
    def setUp(self):
        self.temp = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.target = self.temp / "编辑部 工作台"

    def execute(self, command, *, cwd, payload=None, reject=False):
        env = os.environ.copy()
        env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + env.get("PATH", "")
        env.pop("PYTHONPATH", None)
        data = b"" if payload is None else json.dumps(payload, ensure_ascii=False).encode()
        result = subprocess.run(
            command, cwd=cwd, env=env, input=data, check=False, capture_output=True, timeout=30
        )
        stdout = result.stdout.decode("utf-8")
        stderr = result.stderr.decode("utf-8")
        if reject:
            self.assertNotEqual(result.returncode, 0, stdout)
            self.assertNotIn("Traceback", stderr)
        else:
            self.assertEqual(result.returncode, 0, stderr or stdout)
        return stdout

    def install(self, *args, reject=False):
        return self.execute([*PYTHON, INSTALLER, self.target, *args], cwd=self.temp, reject=reject)

    def desk(self, *args):
        return self.execute([*PYTHON, "scripts/desk.py", *args], cwd=self.target)

    def snapshot(self):
        return {
            p.relative_to(self.target): p.read_bytes() for p in self.target.rglob("*") if p.is_file()
        }

    def test_named_project_runs_without_hooks(self):
        self.target.mkdir()
        self.install("--name", "周末读书会", "--goal", "完成首期推荐书单")
        for name in (
            ".agents/skills/project-assistant/SKILL.md",
            ".project-assistant.json",
            "AGENTS.md",
            "README.md",
            "PROJECT.md",
            "PROFILE.md",
            "NOW.md",
            "docs/tasks.md",
            "docs/hooks.md",
            "memory/desk.sqlite3",
            "scripts/desk.py",
            *V2_FILES,
            *V3_FILES,
            *V5_FILES,
            "scripts/taskboard.py",
            "scripts/auto_memory.py",
            "scripts/hooks.py",
            "scripts/stage_seal.py",
        ):
            self.assertTrue((self.target / name).is_file(), name)
        self.assertFalse((self.target / ".codex/hooks.json").exists())
        brief = self.desk("brief")
        for text in ("周末读书会", "完成首期推荐书单"):
            self.assertIn(text, brief)
        self.desk("verify")

    def test_duplicate_install_and_unrelated_workspace_do_not_modify_data(self):
        self.install()
        before = self.snapshot()
        self.install("--name", "另一项目", reject=True)
        self.assertEqual(self.snapshot(), before)
        self.target = self.temp / "其他项目"
        self.target.mkdir()
        (self.target / "PROJECT.md").write_text("原有项目内容", encoding="utf-8")
        before = self.snapshot()
        self.install(reject=True)
        self.install("--upgrade", reject=True)
        self.assertEqual(self.snapshot(), before)

    def older_manifest(self, version):
        # Only emulate managed-file sets. The restored scripts run after upgrade.
        marker = self.target / ".project-assistant.json"
        meta = json.loads(marker.read_bytes())
        meta["version"] = version
        removed = ["docs/hooks.md"]
        if version in ("0.1.0", "0.2.0"):
            removed.extend(V5_FILES + V3_FILES)
        if version == "0.1.0":
            removed.extend(V2_FILES)
        else:
            for path in RETIRED:
                # An older managed module must never be imported to perform the upgrade.
                data = b"raise RuntimeError('retired module')"
                (self.target / path).write_bytes(data)
                meta["managed"][path] = hashlib.sha256(data).hexdigest()
        for path in removed:
            (self.target / path).unlink()
            del meta["managed"][path]
        guide = self.target / "README.md"
        guide.write_text("旧版工作区手册", encoding="utf8")
        with (self.target / "scripts/desk.py").open("a", encoding="utf8") as out:
            out.write("\n# 上一发行版\n")
        for path in ("README.md", "scripts/desk.py"):
            meta["managed"][path] = hashlib.sha256((self.target / path).read_bytes()).hexdigest()
        marker.write_text(json.dumps(meta), encoding="utf8")

    def test_upgrade_refuses_collision_with_user_file_in_new_manifest(self):
        self.install()
        self.older_manifest("0.1.0")
        (self.target / "scripts/doctor.py").write_text("# custom", encoding="utf8")
        before = self.snapshot()
        self.install("--upgrade", reject=True)
        self.assertEqual(self.snapshot(), before)

    @unittest.skipUnless(sys.platform == "win32", "Windows generated configuration")
    def test_upgrade_preserves_unchanged_hook_identity(self):
        self.install("--auto-memory")
        self.older_manifest("0.1.0")
        hook = self.target / ".codex/hooks.json"
        original = hook.stat()
        self.install("--upgrade")
        updated = hook.stat()
        self.assertEqual((original.st_ino, original.st_mtime_ns), (updated.st_ino, updated.st_mtime_ns))
        self.assertTrue((self.target / "scripts/configure.py").is_file())
        self.assertFalse((self.target / "memory/tutorial.sqlite3").exists())

    def test_no_tutorial_installed_or_exposed(self):
        self.install("--tutorial", "quick", reject=True)
        self.assertFalse(self.target.exists())
        self.assertNotIn("--tutorial", self.install("--help"))
        self.install()
        for name in (*RETIRED, "memory/tutorial.sqlite3"):
            self.assertFalse((self.target / name).exists())
        # Foreign files with retired names never belonged to this workspace's program.
        for name in RETIRED:
            (self.target / name).write_bytes(b"unmanaged")
        self.install("--upgrade")
        for name in RETIRED:
            self.assertEqual((self.target / name).read_bytes(), b"unmanaged")

    def test_modified_retired_files_are_not_deleted(self):
        self.install()
        self.older_manifest("0.5.0")
        for name in RETIRED:
            path = self.target / name
            original = path.read_bytes()
            path.write_bytes(b"customized")
            before = self.snapshot()
            self.install("--upgrade", reject=True)
            self.assertEqual(self.snapshot(), before)
            path.write_bytes(original)

    def test_failed_upgrade_rolls_back_retired_files_and_manifest(self):
        self.install()
        self.older_manifest("0.5.0")
        (self.target / "NOW.md").write_text("模拟校验失败", encoding="utf8")
        before = self.snapshot()
        self.install("--upgrade", reject=True)
        self.assertEqual(self.snapshot(), before)
        self.desk("rebuild")
        self.install("--upgrade")
        self.assertTrue((self.target / "docs/hooks.md").is_file())
        for name in RETIRED:
            self.assertFalse((self.target / name).exists())

    def test_v2_conflicting_new_files_are_not_overwritten(self):
        self.install()
        self.older_manifest("0.2.0")
        (self.target / "scripts/selection.py").write_text("# my own module", encoding="utf8")
        before = self.snapshot()
        self.install("--upgrade", reject=True)
        self.assertEqual(self.snapshot(), before)

    def test_v2_preserves_private_files(self):
        self.install()
        self.desk(
            "note",
            "N7",
            "--kind",
            "fact",
            "--title",
            "页数",
            "--summary",
            "清单有十页",
            "--source",
            "目录草稿",
        )
        (self.target / "memory/auto.paused").touch()
        self.older_manifest("0.2.0")
        # v0.2 had no lifecycle or review tables. Read-only use must keep its database intact.
        database = self.target / "memory/desk.sqlite3"
        with closing(sqlite3.connect(database)) as db, db:
            db.executescript(
                "DROP TABLE memory_reviews; DROP TABLE memory_policy; DROP TABLE memory_state;"
            )
        before = self.snapshot()
        self.install("--upgrade")
        for path, original in before.items():
            if path.parts[0] == "memory" or path.name in ("NOW.md", "PROJECT.md", "PROFILE.md"):
                self.assertEqual((self.target / path).read_bytes(), original, str(path))
        for name in V3_FILES:
            self.assertEqual((self.target / name).read_bytes(), (INSTALLER.parent / name).read_bytes())
        for name in RETIRED:
            self.assertFalse((self.target / name).exists())
        self.assertIn("清单有十页", self.desk("show", "N7"))
        self.desk("verify")
        self.assertEqual(database.read_bytes(), before[database.relative_to(self.target)])
        self.desk("layer", "N7", "--set", "core", "--reason", "印刷依据")
        self.assertIn("核心", self.desk("layer", "N7"))
        self.desk("verify")

    def test_legacy_manifest_requires_exact_version_and_set(self):
        self.install()
        self.older_manifest("0.2.0")
        marker = self.target / ".project-assistant.json"
        meta = json.loads(marker.read_bytes())
        meta["version"] = "0.1.0"
        marker.write_text(json.dumps(meta), encoding="utf8")
        before = self.snapshot()
        self.install("--upgrade", reject=True)
        self.assertEqual(self.snapshot(), before)

    def test_upgrade_preserves_user_files_records_and_task_history(self):
        self.install()
        for name, text in (
            ("PROJECT.md", "项目说明第二版"),
            ("PROFILE.md", "优先使用简短句子"),
            ("书单 草稿.md", "暂定第三章"),
        ):
            (self.target / name).write_text(text, encoding="utf-8")
        self.desk(
            "note",
            "N1",
            "--kind",
            "decision",
            "--title",
            "选书标准",
            "--summary",
            "每人推荐一本",
            "--source",
            "读书会讨论",
        )
        self.desk(
            "task",
            "T1",
            "--state",
            "next",
            "--title",
            "编辑书单",
            "--step",
            "合并推荐",
            "--evidence",
            "书单 草稿.md",
        )
        self.desk("claim", "T1", "--owner", "小编", "--version", "1")
        history = self.desk("timeline", "T1")
        self.older_manifest("0.1.0")
        original = self.snapshot()
        self.install("--upgrade")
        for source, installed in (
            ("scripts/desk.py", "scripts/desk.py"),
            ("docs/guide.md", "README.md"),
        ):
            after = (self.target / installed).read_bytes()
            self.assertNotEqual(after, original[Path(installed)])
            self.assertEqual(after, (INSTALLER.parent / source).read_bytes())
        for name in ("PROJECT.md", "PROFILE.md", "书单 草稿.md"):
            self.assertEqual((self.target / name).read_bytes(), original[Path(name)])
        self.assertIn("每人推荐一本", self.desk("show", "N1"))
        self.assertEqual(self.desk("timeline", "T1"), history)
        self.assertIn("小编", self.desk("brief"))
        self.assertFalse((self.target / ".codex/hooks.json").exists())
        self.desk("verify")

    def test_upgrade_rejects_modified_program(self):
        self.install()
        with (self.target / "scripts/desk.py").open("a", encoding="utf-8") as output:
            output.write("\n# 用户保留的修改\n")
        before = self.snapshot()
        self.install("--upgrade", reject=True)
        self.assertEqual(self.snapshot(), before)

    @unittest.skipUnless(sys.platform == "win32", "Windows hook support required")
    def test_upgrade_preserves_existing_hooks_and_rolls_back_if_verification_fails(self):
        self.install()
        custom = self.target / ".codex/hooks.json"
        custom.parent.mkdir(exist_ok=True)
        custom.write_text('{"hooks": {}}', encoding="utf-8")
        before = self.snapshot()
        self.install("--upgrade", "--auto-memory", reject=True)
        self.assertEqual(self.snapshot(), before)
        custom.unlink()
        (self.target / "NOW.md").write_text("模拟故障", encoding="utf-8")
        before = self.snapshot()
        self.install("--upgrade", "--auto-memory", reject=True)
        self.assertEqual(self.snapshot(), before)
        self.desk("rebuild")
        self.install("--upgrade", "--auto-memory")
        self.hooks()

    def hooks(self):
        config = json.loads((self.target / ".codex/hooks.json").read_bytes())
        entries = config["hooks"]
        self.assertEqual(set(entries), {"SessionStart", "UserPromptSubmit", "Stop", "Interrupt"})
        commands = {}
        for event, groups in entries.items():
            (group,) = groups
            (rule,) = group["hooks"]
            self.assertEqual(rule["type"], "command")
            command = rule["command"]
            path = re.fullmatch(r'python -X utf8 -B "([^"]+)"', command)
            self.assertIsNotNone(path, command)
            self.assertEqual(Path(path.group(1)), self.target / "scripts/hooks.py")
            commands[event] = command
        return commands

    def emit(self, commands, event, *, outside=False, **fields):
        cwd = self.temp if outside else self.target
        payload = {
            "hook_event_name": event,
            "session_id": "review",
            "turn_id": "first",
            "cwd": str(cwd),
            **fields,
        }
        return json.loads(self.execute(commands[event], cwd=cwd, payload=payload))

    @unittest.skipUnless(sys.platform == "win32", "Windows hook command and DPAPI required")
    def test_generated_hooks_run_only_in_project_and_survive_relocation(self):
        self.install("--auto-memory")
        commands = self.hooks()
        for event, fields in (
            ("SessionStart", {"source": "startup"}),
            ("UserPromptSubmit", {"prompt": "【留档】外部消息"}),
            ("Stop", {"last_assistant_message": "外部答复"}),
        ):
            self.assertEqual(self.emit(commands, event, outside=True, **fields), {})
        self.assertFalse(list((self.target / "memory/pending").glob("*.json")))
        startup = self.emit(commands, "SessionStart", source="startup")
        self.assertIn("scripts/doctor.py --startup", startup["hookSpecificOutput"]["additionalContext"])
        self.emit(commands, "UserPromptSubmit", prompt="【留档】本期封面使用木刻")
        before = self.snapshot()
        self.install("--upgrade", "--no-auto-memory", reject=True)
        self.assertEqual(self.snapshot(), before)
        receipt = self.emit(commands, "Stop", last_assistant_message="请核对插图")
        match = re.search(r"H-[a-f0-9]{20}", receipt["systemMessage"])
        self.assertIsNotNone(match)
        key = match.group()
        self.assertIn("本期封面使用木刻", self.desk("show", key, "--role", "user"))
        self.assertIn("请核对插图", self.desk("show", key, "--role", "assistant"))
        self.assertNotIn("外部消息", self.desk("show", key))
        self.target = self.target.rename(self.temp / "出版部 新工作台")
        self.install("--upgrade")
        refreshed = self.hooks()
        self.assertNotEqual(refreshed, commands)
        self.assertEqual(self.emit(refreshed, "SessionStart", source="startup"), startup)
        self.install("--upgrade", "--no-auto-memory")
        self.assertFalse((self.target / ".codex/hooks.json").exists())
        self.assertIn(key, self.desk("find", "木刻"))
        self.install("--upgrade", "--auto-memory")
        self.assertEqual(self.hooks(), refreshed)
        self.desk("verify")


if __name__ == "__main__":
    unittest.main()
