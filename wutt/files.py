"""Reading and writing the project's files without changing more than wutt means to change."""

from __future__ import annotations

import codecs
import contextlib
import hashlib
import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any

import typer
from pydantic import TypeAdapter

CACHE = ".wutt/cache"
NEVER_DOCS = {".git", ".wutt", "node_modules"}
OURS = re.compile(r"[0-9a-f]{40}\.json")   # a file that `remember` wrote


def read(path: Path) -> str:
    """The text of a file, without a byte-order mark and with plain newlines, so that offsets are simple."""
    return path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")


def write(path: Path, text: str) -> None:
    """Write a text that `read` returned, with the byte-order mark and line endings the file has now."""
    old = path.read_bytes() if path.exists() else b""
    if old.count(b"\r\n") * 2 > old.count(b"\n"):
        text = text.replace("\n", "\r\n")
    path.write_bytes((codecs.BOM_UTF8 if old.startswith(codecs.BOM_UTF8) else b"") + text.encode("utf-8"))


def place_of(path: Path) -> Path:
    """The full path of a file. A symlink keeps its own, because a symlinked page goes by its place in the docs."""
    return path.parent.resolve() / path.name if path.is_symlink() else path.resolve()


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


def home() -> Path:
    """The folder for what wutt keeps for a user. It is outside every project, so no repository can bring its own."""
    return Path(typer.get_app_dir("wutt"))


def read_json(path: Path, form: Any) -> Any:
    """What a file of wutt's own holds, or None if it isn't JSON of this form, such as `dict[str, list[str]]`."""
    try:
        return TypeAdapter(form).validate_json(path.read_bytes(), strict=True)
    except (OSError, ValueError):
        return None


def read_cache(root: Path, name: str, form: Any) -> Any:
    """A value of this form from .wutt/cache, or None.

    JSON only: the folder may come with a repo nobody has reviewed (ADR 0036). So nothing that decides what wutt reports
    about the docs may stand here, only what the hooks have already told somebody.
    """
    return read_json(root / CACHE / name, form)


def write_cache(root: Path, name: str, value: Any) -> bool:
    """Store a value in .wutt/cache, and say whether that worked.

    An agent's sandbox, for one, may not allow it. wutt can check the docs without a cache, so that is no error, but
    whoever relies on finding the value again has to look at the answer.
    """
    path = root / CACHE / name
    ignore = root / ".wutt" / ".gitignore"
    try:
        if not path.parent.resolve().is_relative_to(root.resolve()):
            return False   # the folder may come with a repo, and a symlink in it could lead anywhere
        path.parent.mkdir(parents=True, exist_ok=True)
        if not os.path.lexists(ignore):
            ignore.write_text("# Written by wutt: this folder is a cache.\n*\n", encoding="utf-8")
    except OSError:
        return False
    return write_json(path, value)


def write_json(path: Path, value: Any) -> bool:
    """Store a value in a file of wutt's own, and say whether that worked."""
    # The hooks of several sessions may run at once, and none of them may read half a file.
    new = path.with_name(f"{path.name}.{os.getpid()}.tmp")
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        new.unlink(missing_ok=True)
        with new.open("x", encoding="utf-8") as f:   # never through a symlink that is there already
            f.write(json.dumps(value, sort_keys=True))
        _replace(new, path)
    except OSError:
        return False
    return True


def _replace(new: Path, path: Path) -> None:
    for _ in range(20):
        try:
            os.replace(new, path)
            return
        except PermissionError:   # on Windows, while another process has the file open
            time.sleep(0.01)
    os.replace(new, path)


def recall(root: Path, name: str, key: str | None, form: Any) -> Any:
    """What `remember` stored last under this key, or None if there is nothing of this form."""
    return None if key is None else read_cache(root, f"{name}/{_file_of(key)}", form)


def remember(root: Path, name: str, key: str, value: Any, limit: int) -> bool:
    """Store a value under a key, keep the last `limit` keys, and say whether that worked.

    Each key has a file of its own, so two sessions never overwrite what the other has noted.
    """
    if not write_cache(root, f"{name}/{_file_of(key)}", value):
        return False
    kept = root / CACHE / name / _file_of(key)
    ours = [p for p in kept.parent.iterdir() if OURS.fullmatch(p.name) and p != kept]   # others may keep files here too
    for old in sorted(ours, key=_modified, reverse=True)[limit - 1:]:
        with contextlib.suppress(OSError):   # on Windows, another hook may be reading it
            old.unlink()
    return True


def _file_of(key: str) -> str:
    """A key comes from outside, and could otherwise lead to another folder."""
    return hashlib.sha1(key.encode()).hexdigest() + ".json"


def _modified(path: Path) -> float:
    try:
        return path.stat().st_mtime
    except OSError:   # another hook has just deleted it
        return 0.0


def git(root: Path, *args: str, asks: bytes = b"") -> bytes | None:
    """What a Git command prints when it runs in this folder and reads `asks`, or None if it fails or there is no Git.

    The repository's settings may come from a stranger, because an archive can contain a `.git`, and a clone a folder
    that Git takes for one. They can name programs, which Git runs above all when it looks at the working files, as
    `git status` does. So use only commands that read what is committed. Fetching something that this clone lacks may
    run a program, too, and is turned off: the first setting is for newer versions of Git, the second for all others.
    """
    env = {**os.environ, "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": "none"}
    try:
        return subprocess.run([_program("git"), "-C", str(root), *args], input=asks, env=env,  # noqa: S603
                              capture_output=True, timeout=10, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        return None


def _program(name: str) -> str:
    """A program by its full path. Windows would first look for it in the current folder, which may be the project."""
    file = f"{name}.exe" if os.name == "nt" else name
    for folder in map(Path, os.get_exec_path()):
        if folder.is_absolute() and (folder / file).is_file() and os.access(folder / file, os.X_OK):
            return str(folder / file)
    raise FileNotFoundError(name)


def committed(root: Path, commit: str, paths: list[Path]) -> dict[Path, bytes] | None:
    """What a commit has under these paths, with plain newlines and without what it lacks, or None without Git."""
    top = root.resolve()
    names = {p: Path(os.path.relpath(p.resolve(), top)).as_posix() for p in paths}   # Git has no text for a symlink
    asked = [p for p in paths if "\n" not in names[p]]                               # and it reads one name per line
    told = git(root, "cat-file", "--batch", asks="".join(f"{commit}:./{names[p]}\n" for p in asked).encode())
    if told is None:
        return None
    found, at = {}, 0
    for p in asked:   # for each, a line that ends in the size of the text, then the text and a newline
        text = told.index(b"\n", at) + 1
        line, at = told[at:text].split(), text
        if line[-1].isdigit():   # else the commit has no such text
            at += int(line[-1]) + 1
            found[p] = told[text:at - 1].replace(b"\r\n", b"\n")
    return found
