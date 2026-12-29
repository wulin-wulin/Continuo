"""End-to-end first-use and fault diagnostics, exclusively in disposable directories."""

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("isolated_doctor", ROOT / "scripts/doctor.py")
doctor = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(doctor)
RUNTIME = importlib.util.spec_from_file_location("isolated_embedded", ROOT / "scripts/embedded.py")
embedded = importlib.util.module_from_spec(RUNTIME)
RUNTIME.loader.exec_module(embedded)


class DoctorTests(unittest.TestCase):
    def setUp(self):
        self.temp = Path(self.enterContext(tempfile.TemporaryDirectory())).resolve()
        self.root = self.temp / "旅行 小册子"
        self.launcher = [sys.executable, "-E", "-S"]
        self.env = os.environ.copy()
        self.env["PATH"] = str(Path(sys.executable).parent) + os.pathsep + self.env.get("PATH", "")

    def cli(self, *args, folder=None, code=0, payload=None):
        r = subprocess.run(
            [*self.launcher, "-X", "utf8", "-B", *args],
            cwd=folder or self.root,
            check=False,
            capture_output=True,
            timeout=20,
            encoding="utf8",
            env=self.env,
            input=json.dumps(payload) if payload else "",
        )
        self.assertEqual(r.returncode, code, r.stderr + r.stdout)
        self.assertNotIn("Traceback", r.stderr)
        return r.stdout.strip()

    def install(self, *args):
        self.cli(ROOT / "install.py", self.root, *args, folder=self.temp)

    def report(self, code=0):
        return json.loads(self.cli("scripts/doctor.py", "--json", code=code))["checks"]

    def state(self):
        return self.report()["hooks"]["code"]

    def hook(self, name, turn="one", **fields):
        return json.loads(
            self.cli(
                "scripts/hooks.py",
                payload={
                    "cwd": str(self.root),
                    "hook_event_name": name,
                    "session_id": "trial-session",
                    "turn_id": turn,
                    **fields,
                },
            )
        )

    def snapshot(self):
        return {f.relative_to(self.root): f.read_bytes() for f in self.root.rglob("*") if f.is_file()}

    def test_launcher_once_and_no_private_data_in_distribution(self):
        for name in ("install.py", "templates/AGENTS.md", "scripts/doctor.py"):
            (self.root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, self.root / name)
        before = self.snapshot()
        self.assertIn("首次提问", self.cli("scripts/doctor.py", "--startup"))
        self.assertEqual(before, self.snapshot())
        self.assertIn("完整教程", self.cli("scripts/doctor.py", "--offer"))
        self.assertEqual(self.cli("scripts/doctor.py", "--offer"), "")
        self.assertNotIn("首次提问", self.cli("scripts/doctor.py", "--startup"))
        self.assertFalse((self.root / "memory").exists())

    def test_read_only_checks_no_automatic_invite_consumption(self):
        self.install()
        before = self.snapshot()
        for _ in range(2):
            out = self.cli("scripts/doctor.py", "--startup")
            self.assertIn("首次使用", out)
            self.assertIn("未完成 0 项", out)
        checks = self.report()
        for key in ("profile", "project"):
            self.assertEqual(checks[key]["code"], "blank")
        self.assertEqual(checks["database"]["code"], "ok")
        self.assertEqual(checks["skill"]["code"], "installed")
        self.assertIn(checks["hooks"]["code"], ("off", "unsupported"))
        self.assertEqual(before, self.snapshot())
        self.cli("scripts/doctor.py", "--offer", code=2)
        self.assertIn("完整教程", self.cli("scripts/tutorial.py", "offered"))
        self.assertNotIn("首次使用", self.cli("scripts/doctor.py", "--startup"))
        self.cli("scripts/tutorial.py", "dismiss")
        self.assertNotIn("新手", self.cli("scripts/doctor.py", "--startup"))
        self.assertEqual(self.report()["tutorial"]["code"], "dismiss")

    def test_progress_survives_upgrade_and_private_details_not_in_report(self):
        self.install("--name", "仅在当地展示", "--goal", "私有工作目标", "--tutorial", "full")
        (self.root / "PROFILE.md").write_text("这是仅供本机的协作偏好", encoding="utf8")
        self.cli("scripts/tutorial.py", "next")
        self.assertIn("2/5", self.cli("scripts/doctor.py", "--startup"))
        self.cli("scripts/tutorial.py", "pause")
        self.cli(ROOT / "install.py", self.root, "--upgrade", folder=self.temp)
        out = self.cli("scripts/doctor.py", "--json")
        self.assertNotIn("仅在当地展示", out)
        self.assertNotIn("私有工作目标", out)
        self.assertNotIn("仅供本机", out)
        self.assertNotIn(str(self.root), out)
        checks = json.loads(out)["checks"]
        self.assertEqual(checks["tutorial"]["code"], "paused")
        for key in ("project", "profile"):
            self.assertEqual(checks[key]["code"], "present")
        self.assertNotIn("2/5", self.cli("scripts/doctor.py", "--startup"))
        self.cli("scripts/tutorial.py", "resume")
        self.assertIn("2/5", self.cli("scripts/doctor.py", "--startup"))

    def test_missing_database_or_broken_marker_cannot_reinitialize(self):
        self.install()
        (self.root / "memory/desk.sqlite3").unlink()
        self.assertEqual(self.report(1)["database"]["code"], "missing")
        self.assertNotIn("未完成 0 项", self.cli("scripts/doctor.py", "--startup", code=1))
        self.assertFalse((self.root / "memory/desk.sqlite3").exists())
        (self.root / ".project-assistant.json").write_text("{}", encoding="utf8")
        self.assertEqual(self.report(1)["workspace"]["code"], "invalid")
        self.assertFalse((self.root / ".setup-invited").exists())

    def test_damage_is_visible_even_when_dismissed(self):
        self.install("--tutorial", "dismiss")
        (self.root / doctor.SKILL).unlink()
        self.assertIn("技能文件缺失", self.cli("scripts/doctor.py", "--startup"))
        (self.root / "memory/desk.sqlite3").write_bytes(b"corrupt")
        self.assertIn(self.report(1)["database"]["code"], ("broken", "unavailable"))
        self.assertEqual((self.root / "memory/desk.sqlite3").read_bytes(), b"corrupt")

    @unittest.skipUnless(sys.platform == "win32", "Windows event delivery")
    def test_unbundled_hooks_still_check_system_python(self):
        self.install("--auto-memory")
        self.env["PATH"] = ""
        warning = self.report()["hooks"]
        self.assertEqual(warning["code"], "launcher")
        self.assertIn("Continuo EXE", warning["text"])

    @unittest.skipUnless(sys.platform == "win32", "Windows embedded runtime")
    def test_bundled_prompts_and_isolated_demo_without_python_on_path(self):
        runtime = ROOT / ".validation/v5" / embedded.FILENAME
        if not runtime.is_file():
            self.skipTest("缺少内置 Python 缓存，请先运行 python -X utf8 -B tools/fetch_runtime.py")
        self.install("--embedded-runtime", runtime, "--auto-memory")
        self.launcher = [self.root / embedded.EXE]
        self.env.update(PATH="", PYTHONHOME="ignored", PYTHONPATH="ignored")
        prefix = embedded.COMMAND + " -X utf8 -B scripts/"
        checks = self.report()
        self.assertIn(embedded.VERSION, checks["python"]["text"])
        self.assertEqual(checks["hooks"]["code"], "configured")
        self.assertIn(prefix + "tutorial.py offered", self.cli("scripts/doctor.py", "--startup"))
        start = self.hook("SessionStart", source="startup")["hookSpecificOutput"]["additionalContext"]
        self.assertIn(prefix + "doctor.py --startup", start)
        self.assertIn(prefix + "desk.py brief", start)
        advice = self.hook("UserPromptSubmit", prompt="整理目录")["hookSpecificOutput"][
            "additionalContext"
        ]
        self.assertIn(prefix + "auto_memory.py keep H-", advice)
        self.assertNotIn(str(self.root), start + advice)
        self.assertIn("完整教程", self.cli("scripts/tutorial.py", "offered"))
        quick = self.cli("scripts/tutorial.py", "quick")
        self.assertIn(prefix + "doctor.py", quick)
        self.assertIn(prefix + "configure.py enable", quick)
        self.assertIn(prefix + "tutorial.py status", self.cli("scripts/doctor.py", "--startup"))
        before = self.snapshot()
        self.assertIn("S1 v4 已完成", self.cli("scripts/tutorial.py", "demo"))
        self.assertEqual(before, self.snapshot())
        (self.root / doctor.HOOKS).unlink()
        self.assertIn(prefix + "configure.py repair", self.report(1)["hooks"]["text"])

    def test_broken_runtime_does_not_fall_back_to_system_python_or_claim_hooks_ready(self):
        self.install()
        marker = self.root / doctor.MARKER
        meta = json.loads(marker.read_bytes())
        meta.update(runtime={"invalid": True}, auto_memory=True)
        marker.write_text(json.dumps(meta), encoding="utf8")
        before = self.snapshot()
        checks = self.report(1)
        self.assertEqual(checks["python"]["code"], "runtime")
        self.assertEqual(checks["python"]["severity"], "error")
        self.assertEqual(checks["hooks"]["code"], "launcher")
        self.assertNotIn("tutorial.py offered", self.cli("scripts/doctor.py", "--startup", code=1))
        self.assertEqual(before, self.snapshot())

    def test_unmanaged_configuration_is_not_adopted(self):
        self.install()
        path = self.root / doctor.HOOKS
        path.parent.mkdir()
        path.write_bytes(b'{"hooks": {}}')
        before = self.snapshot()
        self.assertEqual(self.state(), "custom")
        self.assertEqual(self.snapshot(), before)

    @unittest.skipUnless(sys.platform == "win32", "Windows event delivery")
    def test_configured_event_and_selected_capture_are_distinct(self):
        self.install("--auto-memory")
        self.assertEqual(self.state(), "configured")
        self.hook("SessionStart", source="startup")
        self.assertEqual(self.state(), "triggered")
        self.hook("UserPromptSubmit", prompt="【留档】一片树叶")
        self.assertEqual(self.state(), "triggered")
        receipt = self.hook("Stop", last_assistant_message="叶脉")
        key = receipt["systemMessage"].split()[-1]
        self.assertEqual(self.state(), "verified")
        self.cli("scripts/auto_memory.py", "pause")
        self.assertEqual(self.state(), "paused")
        self.cli("scripts/auto_memory.py", "resume")
        batch = self.cli("scripts/desk.py", "review", "preview", key).split()[1]
        self.cli("scripts/desk.py", "review", "delete", batch, "--confirm", key)
        self.assertEqual(self.state(), "triggered")
        self.hook("UserPromptSubmit", "two", prompt="【留档】一朵花")
        self.hook("Stop", "two", last_assistant_message="")
        self.assertEqual(self.state(), "failed")

    @unittest.skipUnless(sys.platform == "win32", "Windows event delivery")
    def test_moved_missing_and_custom_hooks_never_show_success(self):
        self.install("--auto-memory")
        self.hook("SessionStart", source="startup")
        self.root = self.root.rename(self.temp / "新目录")
        self.assertEqual(self.state(), "relocated")
        self.cli("scripts/configure.py", "repair")
        self.assertEqual(self.state(), "configured")
        path = self.root / doctor.HOOKS
        path.unlink()
        self.assertEqual(self.report(1)["hooks"]["code"], "missing")
        self.cli("scripts/configure.py", "repair")
        self.assertEqual(self.state(), "configured")
        path.write_bytes(b'{"hooks":{}}')
        self.assertEqual(self.state(), "changed")
        self.assertEqual(path.read_bytes(), b'{"hooks":{}}')

    def test_stale_is_about_inactivity_not_low_message_count(self):
        now = time.time()
        events = dict.fromkeys(("start", "submit", "stop", "failure", "capture"), 0)
        events["start"] = now - 20 * doctor.DAY
        self.assertEqual(doctor.event_health(events, now)["code"], "stale")
        events["submit"] = now
        self.assertEqual(doctor.event_health(events, now)["code"], "triggered")
        events["capture"] = now - 18 * doctor.DAY
        self.assertEqual(doctor.event_health(events, now)["code"], "verified")
        events["stop"] = now - 15 * doctor.DAY
        self.assertEqual(doctor.event_health(events, now)["code"], "stale")
        events["stop"] = now
        self.assertEqual(doctor.event_health(events, now)["code"], "verified")


if __name__ == "__main__":
    unittest.main()
