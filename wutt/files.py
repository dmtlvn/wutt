"""Reading and writing the project's files without changing more than wutt means to change."""

from __future__ import annotations

import codecs
import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any

CACHE = ".wutt/cache"
NEVER_DOCS = {".git", ".wutt", "node_modules"}


def read(path: Path) -> str:
    """The text of a file, without a byte-order mark and with plain newlines, so that offsets are simple."""
    return path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")


def write(path: Path, text: str) -> None:
    """Write a text that `read` returned, with the byte-order mark and line endings the file has now."""
    old = path.read_bytes() if path.exists() else b""
    if old.count(b"\r\n") * 2 > old.count(b"\n"):
        text = text.replace("\n", "\r\n")
    path.write_bytes((codecs.BOM_UTF8 if old.startswith(codecs.BOM_UTF8) else b"") + text.encode("utf-8"))


def plain(node: Any) -> Any:
    """What a YAML file says, as ordinary Python values without the positions that ruamel.yaml keeps."""
    if isinstance(node, dict):
        return {str(k): plain(v) for k, v in node.items()}
    if isinstance(node, list):
        return [plain(v) for v in node]
    if isinstance(node, str):
        return str(node)
    return node


def docs_files(docs: Path, suffixes: tuple[str, ...] = ("",)) -> list[Path]:
    """Every file in the docs folder whose name ends in one of `suffixes`, in any case, apart from Git's data, wutt's
    cache and installed packages (ADR 0019).

    The docs folder may be the whole project, and wutt must neither check nor fix what others wrote there.
    """
    out: list[Path] = []
    for folder, subfolders, names in os.walk(docs):
        subfolders[:] = [s for s in subfolders if not _never_docs(Path(folder, s))]
        out += [Path(folder, name) for name in names if name.lower().endswith(suffixes)]   # before costlier tests
    return sorted(p for p in out if p.is_file())


def in_docs(path: Path, docs: Path) -> bool:
    """Whether `docs_files` would find a file, without looking through the folder."""
    return docs in path.parents and not any(_never_docs(f) for f in path.parents if docs in f.parents)


def _never_docs(folder: Path) -> bool:
    return folder.name in NEVER_DOCS or (folder / "pyvenv.cfg").is_file()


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


def recall(root: Path, name: str, key: str | None) -> Any:
    """What `remember` stored last under this key, or None."""
    entry = (read_cache(root, name) or {}).get(key)
    return entry["value"] if isinstance(entry, dict) and "value" in entry else None


def remember(root: Path, name: str, key: str, value: Any, limit: int) -> None:
    """Store a value under a key in a cache file, which keeps the last `limit` of them."""
    entries = {k: e for k, e in (read_cache(root, name) or {}).items() if isinstance(e, dict) and "at" in e}
    entries[key] = {"at": time.time(), "value": value}
    write_cache(root, name, dict(sorted(entries.items(), key=lambda e: e[1]["at"])[-limit:]))


def git(root: Path, *args: str) -> str | None:
    """What a Git command prints when it runs in this folder, or None if it fails or there is no Git."""
    try:
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True,  # noqa: S603, S607
                              encoding="utf-8", timeout=10, check=True).stdout
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError):
        return None
