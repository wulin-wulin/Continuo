"""Best-effort event timestamps for one installation, never chat text or session IDs.

The hook caller holds the existing workspace mutex. Readers need no lock.
Events prove that a hook command ran, not which client invoked it.
"""

import hashlib
import json
import os
import sqlite3
import tempfile
import time
from contextlib import closing
from pathlib import Path

_FIELDS = ("start", "submit", "stop", "capture", "failure")
_FILE = "hook-receipts.json"


def _binding(root):
    config = root / ".codex" / "hooks.json"
    if config.resolve() != config or not config.is_file() or config.stat().st_size > 131072:
        return None
    attrs = config.stat()
    key = f"{os.path.normcase(str(config))}|{attrs.st_ino}|{attrs.st_mtime_ns}|"
    return hashlib.sha256(key.encode() + config.read_bytes()).hexdigest()


def _read(path, binding):
    if path.resolve() != path or path.is_symlink():
        raise ValueError("Redirected receipt path")
    fields = dict.fromkeys(_FIELDS, 0)
    if not path.is_file() or path.stat().st_size > 2048:
        return fields
    try:
        data = json.loads(path.read_bytes())
    except ValueError:
        return fields
    if not isinstance(data, dict) or data.get("binding") != binding:
        return fields
    # Never copy arbitrary keys or values into the next receipt.
    now = time.time()
    for field in _FIELDS:
        value = data.get(field)
        if type(value) in (int, float) and 0 < value <= now + 5:
            fields[field] = value
    if type(data.get("row")) is int and isinstance(data.get("proof"), str):
        proof = data["proof"]
        if 0 < data["row"] < 2**63 and len(proof) == 64 and all(c in "0123456789abcdef" for c in proof):
            fields.update(row=data["row"], proof=proof)
    return fields


def _proof(root, binding, *, expected=None, row=None):
    """Recheck one live hook-created pair, including after classify or forget."""
    db = root / "memory" / "desk.sqlite3"
    if db.resolve() != db or not db.is_file():
        return None
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True, timeout=0.2)) as conn:
        sql = "SELECT rowid,id,body,sha,captured FROM records WHERE body IS NOT NULL AND "
        result = (
            conn.execute(sql + "id=?", (expected["id"],))
            if expected
            else conn.execute(sql + "rowid=?", (row,))
        ).fetchone()
    if not result:
        return None
    number, rid, body, sha, captured = result
    if hashlib.sha256(body.encode()).hexdigest() != sha:
        return None
    record = json.loads(body)
    source = record.get("capture")
    if (
        source not in ("assistant", "marked")
        or record.get("id") != rid
        or (expected and record != expected)
    ):
        return None
    msgs = record.get("messages", [])
    if (
        len(msgs) < 2
        or msgs[-1].get("role") != "assistant"
        or any(m.get("role") != "user" for m in msgs[:-1])
    ):
        return None
    # Classifying an inbox item may change its summary, but not these fields.
    proof = hashlib.sha256(f"{binding}|{rid}|{source}|{captured}".encode()).hexdigest()
    return (number, proof)


def snapshot(root: Path):
    """Return only Unix times. Unknown, invalid or deleted evidence counts as absent."""
    result = dict.fromkeys(_FIELDS, 0)
    try:
        root = Path(root).resolve()
        key = _binding(root)
        if key:
            data = _read(root / "memory" / _FILE, key)
            result.update({k: data[k] for k in _FIELDS if k != "capture"})
            if (
                data["capture"]
                and "row" in data
                and _proof(root, key, row=data["row"]) == (data["row"], data["proof"])
            ):
                result["capture"] = data["capture"]
    except Exception:  # noqa: BLE001 - diagnostics must tolerate a damaged or busy workspace
        return result
    return result


def stamp(root, event, *, submitted=None, record=None):
    """Record an observed event under the caller's mutex. Failure never blocks capture."""
    try:
        root = Path(root).resolve()
        key = _binding(root)
        if not key or event not in _FIELDS or (event in ("capture", "failure") and submitted != key):
            return None
        path = root / "memory" / _FILE
        data = _read(path, key)
        if event == "capture":
            ref = _proof(root, key, expected=record) if record else None
            if not ref:
                return None
            data.update(row=ref[0], proof=ref[1])
        data["binding"] = key
        data[event] = time.time()
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as temp:
            name = Path(temp.name)
            temp.write(json.dumps(data).encode("ascii"))
        try:
            name.replace(path)
        finally:
            name.unlink(missing_ok=True)
        return key
    except Exception:  # noqa: BLE001 - diagnostics must not change hook behavior
        return None
