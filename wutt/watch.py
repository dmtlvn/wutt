"""What a shell command changed in the docs (ADR 0023).

After an edit, the agent says which file it changed. After a shell command it doesn't, so wutt looks for files that
changed while the command ran.
"""

from __future__ import annotations

import os
import re
import subprocess
import time
from pathlib import Path

from .config import CONFIG_NAME, ConfigError, load_config
from .facts import discover, folders
from .files import read_cache, write_cache
from .glossary import ENTRY_FILES

STATE = "files.json"
LAG = 3.0          # seconds that may pass between the end of a command and the start of the hook
SETTLED = 3600.0   # a change this old can't be the work of a command that has just finished

# Git commands that change files in the docs without anyone writing in them
BRINGS_FILES = re.compile(
    r"(?<![\w-])(?:git(?:\s+-\S+(?:\s+[^-\s]\S*)?)*\s+(?:pull|checkout|switch|merge|rebase|reset|restore|stash|"
    r"cherry-pick|revert|am|worktree|bisect)|gh\s+pr\s+checkout)(?![\w-])")


def now() -> float:
    return time.time()


def changed_at(path: Path) -> float:
    """When a file or folder changed, or 0 if it is gone. A moved file keeps its modification time, but not the other
    one, which Windows doesn't have: there, this is when the file was created."""
    try:
        s = path.stat()
    except OSError:
        return 0.0
    return max(s.st_mtime, s.st_ctime)


def changed_since(root: Path, since: float, command: str) -> list[Path]:
    """The pages, term entries and settings of a project that changed after `since`, also those that are gone.

    Every file that somebody already answers for is remembered as it was, so that two sessions don't both answer for
    the same change.
    """
    config = root / CONFIG_NAME
    try:
        files = _files(root)
    except ConfigError:   # only the command that broke the settings should hear of it
        files = {CONFIG_NAME: config}
        partial = True
    else:
        partial = False
    found = {rel: s for rel, p in files.items() if (s := _state(p))}
    known = read_cache(root, STATE)
    first = not isinstance(known, dict)
    before = dict(found) if first else dict(known)
    after = dict(before)

    changed = []
    for rel, state in found.items():
        if first or before.get(rel) != state:
            at = changed_at(files[rel])
            if at > since:
                changed.append(files[rel])
            if at > since or now() - at > SETTLED:
                after[rel] = state
    for rel in [] if partial else before.keys() - found.keys():
        at = _folder_changed_at(root / rel)
        if at > since:
            changed.append(root / rel)
        if at > since or now() - at > SETTLED:
            del after[rel]
    if first or after != before:
        write_cache(root, STATE, after)
    return _written_here(root, changed) if changed and BRINGS_FILES.search(command) else changed


def answered_for(root: Path, paths: list[Path]) -> None:
    """Note that a session has heard about its edits of these files."""
    known = read_cache(root, STATE)
    if isinstance(known, dict):
        for p in paths:
            known[_rel(root, p)] = _state(p)
        write_cache(root, STATE, {rel: state for rel, state in known.items() if state})


def _files(root: Path) -> dict[str, Path]:
    config, _ = load_config(root / CONFIG_NAME)
    glossary = folders(root, config)[1]
    entries = [p for p in glossary.iterdir() if p.suffix in ENTRY_FILES] if glossary.is_dir() else []
    return {_rel(root, p): p for p in (root / CONFIG_NAME, *entries, *discover(root, config).values())}


def _rel(root: Path, path: Path) -> str:
    return Path(os.path.relpath(path, root)).as_posix()


def _state(path: Path) -> list[int] | None:
    try:
        s = path.stat()
    except OSError:
        return None
    return [s.st_mtime_ns, s.st_size]


def _folder_changed_at(path: Path) -> float:
    """When something was last added to or removed from the folder a file was in, or the nearest one that is left."""
    return changed_at(next(f for f in path.parents if f.is_dir()))


def _written_here(root: Path, paths: list[Path]) -> list[Path]:
    """Leave out the files that are now as in the last commit: `git pull` brought them, and nobody here wrote them."""
    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(root), *args], capture_output=True,  # noqa: S603, S607
                              encoding="utf-8", timeout=10, check=True).stdout
    try:
        top = Path(git("rev-parse", "--show-toplevel").strip()).resolve()
        status = git("status", "--porcelain", "-z", "--no-renames", "--untracked-files=all")
    except (OSError, subprocess.SubprocessError, UnicodeDecodeError):
        return paths
    differ = {top / line[3:] for line in status.split("\0") if line}
    return [p for p in paths if p.parent.resolve() / p.name in differ]
