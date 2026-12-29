"""Maintainers only. Fetch a pinned official runtime into the ignored build cache."""

import hashlib
import sys
import urllib.request
from pathlib import Path

if __package__:
    from . import package
else:
    import package

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
try:
    from embedded import DIGEST, FILENAME, LIMIT, VERSION, verified_archive
finally:
    sys.path.pop(0)

CACHE = Path(".validation/v5") / FILENAME
URL = f"https://www.python.org/ftp/python/{VERSION}/{FILENAME}"


def read(root=ROOT):
    try:
        return verified_archive(package.check_path(root, CACHE))
    except FileNotFoundError:
        raise package.ReleaseError(
            "缺少构建缓存。请先运行 python -X utf8 -B tools/fetch_runtime.py。"
        ) from None
    except ValueError as exc:
        raise package.ReleaseError(str(exc)) from None


def fetch(root=ROOT):
    path = root / CACHE
    if not path.exists():
        for folder in reversed(CACHE.parents):
            if folder.parts:
                (root / folder).mkdir(exist_ok=True)
                package.check_path(root, folder, directory=True)
        with urllib.request.urlopen(URL, timeout=45) as response:
            data = response.read(LIMIT + 1)
        if hashlib.sha256(data).hexdigest() != DIGEST:
            raise package.ReleaseError("官方 Python 归档校验失败，未写入。")
        with path.open("xb") as output:
            output.write(data)
    read(root)
    return CACHE


if __name__ == "__main__":
    try:
        print("已校验", fetch(), DIGEST)
    except (package.ReleaseError, OSError) as exc:
        raise SystemExit(f"运行环境准备失败。{exc}") from None
