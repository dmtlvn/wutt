"""Reading and writing the project's files without changing more than wutt means to change."""

from __future__ import annotations

import codecs
import json
from pathlib import Path
from typing import Any

CACHE = ".wutt/cache"


def read(path: Path) -> str:
    """The text of a file, without a byte-order mark and with plain newlines, so that offsets are simple."""
    return path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")


def write(path: Path, text: str) -> None:
    """Write a text that `read` returned, with the byte-order mark and line endings the file has now."""
    old = path.read_bytes() if path.exists() else b""
    if old.count(b"\r\n") * 2 > old.count(b"\n"):
        text = text.replace("\n", "\r\n")
    path.write_bytes((codecs.BOM_UTF8 if old.startswith(codecs.BOM_UTF8) else b"") + text.encode("utf-8"))


def read_cache(root: Path, name: str) -> Any:
    """A value from .wutt/cache, or None. JSON only: the folder may come with a repo nobody has reviewed."""
    try:
        return json.loads((root / CACHE / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def write_cache(root: Path, name: str, value: Any) -> None:
    path = root / CACHE / name
    path.parent.mkdir(parents=True, exist_ok=True)
    ignore = root / ".wutt" / ".gitignore"
    if not ignore.exists():
        ignore.write_text("# Written by wutt: this folder is a cache.\n*\n", encoding="utf-8")
    path.write_text(json.dumps(value, sort_keys=True), encoding="utf-8")
