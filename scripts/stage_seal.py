"""Protect pending text with Windows current-user DPAPI. Never persist it here."""

import base64
import ctypes
import sys

_PREFIX = "dpapi-v1:"
_CRYPTPROTECT_UI_FORBIDDEN = 0x01


class StageSealError(RuntimeError):
    """Protection or recovery failed. Messages never include caller data."""


class _Blob(ctypes.Structure):
    _fields_ = [("size", ctypes.c_uint32), ("data", ctypes.c_void_p)]

    @classmethod
    def from_bytes(cls, data: bytearray):
        if not 0 < len(data) <= 0xFFFFFFFF:
            raise ValueError
        return cls(len(data), ctypes.addressof(ctypes.c_ubyte.from_buffer(data)))


def _dpapi(data: bytearray, binding: str, *, protect: bool) -> bytearray:
    if sys.platform != "win32":
        raise StageSealError("Windows DPAPI 不可用")

    crypt32 = ctypes.WinDLL("crypt32.dll")
    operation = crypt32.CryptProtectData if protect else crypt32.CryptUnprotectData
    ptr = ctypes.POINTER(_Blob)
    # The description, reserved field and prompt structure are always NULL.
    operation.argtypes = [
        ptr,
        ctypes.c_void_p,
        ptr,
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_uint32,
        ptr,
    ]
    operation.restype = ctypes.c_int
    free = ctypes.WinDLL("kernel32.dll").LocalFree
    free.argtypes = [ctypes.c_void_p]
    free.restype = ctypes.c_void_p

    entropy = bytearray("Project-Assistant/stage/v1\0" + binding, "utf-8")
    source = _Blob.from_bytes(data)
    context = _Blob.from_bytes(entropy)
    result = _Blob()
    try:
        ok = operation(
            ctypes.byref(source),
            None,
            ctypes.byref(context),
            None,
            None,
            _CRYPTPROTECT_UI_FORBIDDEN,
            ctypes.byref(result),
        )
        if not ok or not result.data or not result.size:
            raise StageSealError("Windows DPAPI 操作失败")
        return bytearray((ctypes.c_ubyte * result.size).from_address(result.data))
    finally:
        ctypes.memset(context.data, 0, context.size)
        if result.data:
            ctypes.memset(result.data, 0, result.size)
            if free(result.data):
                raise StageSealError("Windows DPAPI 释放内存失败")


def seal(text: str, binding: str) -> str:
    """Return a versioned ASCII value bound to this user and context."""
    try:
        # A marker gives even an empty string a non-empty DPAPI input.
        data = bytearray("\x01" + text, "utf-8")
        try:
            encrypted = _dpapi(data, binding, protect=True)
        finally:
            data[:] = bytes(len(data))
        return _PREFIX + base64.b64encode(encrypted).decode("ascii")
    except Exception:  # noqa: BLE001 - keep private hook data out of errors
        raise StageSealError("无法保护暂存内容") from None


def unseal(value: str, binding: str) -> str:
    """Recover exact UTF-8 text, refusing plaintext and unknown formats."""
    try:
        if not value.startswith(_PREFIX):
            raise ValueError
        encoded = value[len(_PREFIX) :]
        encrypted = base64.b64decode(encoded, validate=True)
        if not encrypted or base64.b64encode(encrypted).decode("ascii") != encoded:
            raise ValueError
        data = _dpapi(bytearray(encrypted), binding, protect=False)
        try:
            if not data.startswith(b"\x01"):
                raise ValueError
            return str(memoryview(data)[1:], "utf-8")
        finally:
            data[:] = bytes(len(data))
    except Exception:  # noqa: BLE001 - keep private hook data out of errors
        raise StageSealError("无法读取受保护的暂存内容") from None
