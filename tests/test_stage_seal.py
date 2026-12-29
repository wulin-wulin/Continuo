"""Synthetic inputs only. These tests never open a workspace or install hooks."""

import base64
import ctypes
import importlib.util
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

spec = importlib.util.spec_from_file_location(
    "stage_seal", Path(__file__).resolve().parents[1] / "scripts/stage_seal.py"
)
stage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage)


class StageSealTests(unittest.TestCase):
    def test_no_plaintext_fallback(self):
        text = "synthetic-private-input"
        binding = "synthetic-private-binding"
        with patch.object(stage.sys, "platform", "linux"):
            with self.assertRaises(stage.StageSealError) as caught:
                stage.seal(text, binding)
            self.assertNotIn(text, str(caught.exception))
            self.assertNotIn(binding, str(caught.exception))
            with self.assertRaises(stage.StageSealError):
                stage.unseal("dpapi-v1:AAAA", binding)
        with patch.object(stage, "_dpapi", side_effect=OSError(text + binding)):
            with self.assertRaises(stage.StageSealError) as caught:
                stage.seal(text, binding)
            self.assertNotIn(text, str(caught.exception))
            self.assertNotIn(binding, str(caught.exception))

    def test_bad_formats_rejected_before_dpapi(self):
        with patch.object(stage, "_dpapi") as operation:
            for value in (
                "",
                "普通文本",
                "dpapi-v0:AAAA",
                "dpapi-v1:",
                "dpapi-v1:☃",
                "dpapi-v1:AA==\n",
                "dpapi-v1:AB==",
                "dpapi-v1:AA==!",
            ):
                with self.subTest(value=value), self.assertRaises(stage.StageSealError):
                    stage.unseal(value, "test")
            operation.assert_not_called()

    def test_invalid_decrypted_content_is_rejected_and_wiped(self):
        with patch.object(stage, "_dpapi", return_value=bytearray(b"simulated")):
            value = stage.seal("test", "binding")
        for payload in (bytearray(b"missing marker"), bytearray(b"\x01\xff")):
            with (
                patch.object(stage, "_dpapi", return_value=payload),
                self.assertRaises(stage.StageSealError),
            ):
                stage.unseal(value, "binding")
            self.assertEqual(payload, bytes(len(payload)))

    def test_native_failure_frees_output_and_forbids_ui_and_machine_scope(self):
        output = ctypes.create_string_buffer(b"fake")
        api = Mock()
        api.LocalFree.return_value = None

        def fail(source, description, entropy, reserved, prompt, flags, dest):
            result = ctypes.cast(dest, ctypes.POINTER(stage._Blob)).contents
            result.size = ctypes.sizeof(output)
            result.data = ctypes.addressof(output)
            return 0

        api.CryptProtectData.side_effect = fail
        with (
            patch.object(stage.sys, "platform", "win32"),
            patch.object(stage.ctypes, "WinDLL", return_value=api, create=True),
            self.assertRaises(stage.StageSealError),
        ):
            stage.seal("test-only", "turn-7")
        args = api.CryptProtectData.call_args.args
        self.assertEqual((args[1], args[3], args[4], args[5]), (None, None, None, 1))
        self.assertEqual(output.raw, bytes(ctypes.sizeof(output)))
        api.LocalFree.assert_called_once_with(ctypes.addressof(output))

    @unittest.skipUnless(sys.platform == "win32", "requires Windows user DPAPI")
    def test_current_user_roundtrip(self):
        for text, binding in (
            ("", ""),
            ("  中文\n第二行\r\n\0🌞\t", "测试/第七轮"),
            ("example-" * 8192, "a\0b"),
        ):
            with self.subTest(length=len(text)):
                value = stage.seal(text, binding)
                self.assertTrue(value.isascii() and value.startswith("dpapi-v1:"))
                self.assertEqual(stage.unseal(value, binding), text)
                self.assertNotEqual(stage.seal(text, binding), value)
                with self.assertRaises(stage.StageSealError):
                    stage.unseal(value, binding + "-wrong")

    @unittest.skipUnless(sys.platform == "win32", "requires Windows user DPAPI")
    def test_corrupt_ciphertext(self):
        value = stage.seal("只供测试", "test")
        prefix, encoded = value.split(":", 1)
        raw = bytearray(base64.b64decode(encoded))
        changed = raw.copy()
        changed[-1] ^= 1
        for damaged in (changed, raw[:-1]):
            invalid = prefix + ":" + base64.b64encode(damaged).decode("ascii")
            with self.assertRaises(stage.StageSealError):
                stage.unseal(invalid, "test")


if __name__ == "__main__":
    unittest.main()
