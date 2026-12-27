"""What a shell command changed in the docs (ADR 0023).

After an edit, the agent says which file it changed. After a shell command it doesn't, so wutt looks for files that
changed while the command ran.
"""

from __future__ import annotations

import os
import re
import time
from pathlib import Path

from .config import CONFIG_NAME, ConfigError, load_config
from .files import git, place_of, read_cache, write_cache
from .glossary import ENTRY_FILES
from .project import discover, folders

STATE = "files.json"
States = dict[str, list[int]]   # by file, what `_state` returns
MAX_DELAY = 3.0    # seconds that may pass between the end of a command and the start of the hook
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
    files, complete = _watched_files(root)
    found = {rel: state for rel, path in files.items() if (state := _state(path))}
    known = read_cache(root, STATE, States)
    first = known is None
    before = found if known is None else known
    changed_when = {rel: changed_at(files[rel]) for rel, state in found.items() if first or before.get(rel) != state}
    if complete:
        changed_when |= {rel: _folder_changed_at(root / rel) for rel in before.keys() - found.keys()}

    after = dict(before)
    for rel, at in changed_when.items():
        if at > since or now() - at > SETTLED:
            after.pop(rel, None)
            if rel in found:
                after[rel] = found[rel]
    if first or after != before:
        write_cache(root, STATE, after)
    changed = [files.get(rel, root / rel) for rel, at in changed_when.items() if at > since]
    return _written_here(root, changed) if changed and BRINGS_FILES.search(command) else changed


def answered_for(root: Path, paths: list[Path]) -> None:
    """Note that a session has heard about its edits of these files."""
    known = read_cache(root, STATE, States)
    if known is not None:
        for p in paths:
            known[_rel(root, p)] = _state(p)
        write_cache(root, STATE, {rel: state for rel, state in known.items() if state})


def _watched_files(root: Path) -> tuple[dict[str, Path], bool]:
    """The files that count, by their path in the project, and whether that is all of them."""
    try:
        config, _ = load_config(root / CONFIG_NAME)
    except ConfigError:   # only the command that broke the settings should hear of it
        return {CONFIG_NAME: root / CONFIG_NAME}, False
    glossary = folders(root, config)[1]
    entries = [p for p in glossary.iterdir() if p.suffix in ENTRY_FILES] if glossary.is_dir() else []
    return {_rel(root, p): p for p in (root / CONFIG_NAME, *entries, *discover(root, config).values())}, True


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
    top = git(root, "rev-parse", "--show-toplevel")
    status = git(root, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all")
    if top is None or status is None:
        return paths
    differ = {Path(top.strip()).resolve() / line[3:] for line in status.split("\0") if line}
    return [p for p in paths if place_of(p) in differ or p.resolve() in differ]
