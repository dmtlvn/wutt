"""The plugin files that the user has registered on this computer. wutt runs no others (ADR 0044).

Registering a plugin copies it to a folder in the user's home, and wutt runs only that copy. A plugin is known by its
content. So one that has changed since isn't registered, and one that is the same in two worktrees is, in both.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import shlex
import shutil
import tempfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import typer

from .files import docs_files

SOURCE = "source"         # the folder with the copy, for each plugin
ORIGIN = "origin.json"    # the file that says where it comes from


class NotAPlugin(Exception):
    """There is no plugin at a path. The message goes on after the path."""


@dataclass(frozen=True)
class Plugin:
    """The source of a plugin: a Python file, or a folder with an `__init__.py` and all that belongs to it."""
    path: Path
    files: dict[str, bytes]   # by a path that starts with the name of the plugin

    @property
    def key(self) -> str:
        digest = hashlib.sha256()
        for rel, content in sorted(self.files.items()):
            name = os.fsencode(rel)
            digest.update(b"%d %d " % (len(name), len(content)) + name + content)
        return digest.hexdigest()


@dataclass(frozen=True)
class Registered:
    """A plugin as it was when the user registered it."""
    folder: Path
    path: Path   # where it came from
    added: str   # the day

    def files(self) -> dict[str, bytes]:
        return read(self.folder / SOURCE / self.path.name).files


def home() -> Path:
    """It must be outside every project. A repository could otherwise bring plugins that are registered already."""
    return Path(typer.get_app_dir("wutt")) / "plugins"


def read(path: Path) -> Plugin:
    """The plugin at a path, as it is now.

    Leaves out compiled files, because they can hold other code than the source that a person reads.
    """
    if path.is_dir() and (path / "__init__.py").is_file():
        inside = [p.relative_to(path.parent) for p in docs_files(path)]
        wanted = [p for p in inside if p.suffix != ".pyc" and not any(_left_out(name) for name in p.parts[1:])]
        return Plugin(path, {p.as_posix(): (path.parent / p).read_bytes() for p in wanted})
    if path.is_file() and path.suffix == ".py":
        return Plugin(path, {path.name: path.read_bytes()})
    if path.exists():
        raise NotAPlugin("is neither a Python file nor a folder with an `__init__.py`")
    raise NotAPlugin("doesn't exist")


def _left_out(name: str) -> bool:
    return name == "__pycache__" or name.startswith(".")


def find(plugin: Plugin) -> Path | None:
    """The registered copy of exactly this plugin, if there is one."""
    copy = home() / plugin.key / SOURCE / plugin.path.name
    return copy if copy.exists() else None


def why_not(plugin: Plugin, name: str) -> str:
    """What to say about a plugin without a copy, which the settings call `name`."""
    command = f"`wutt plugin add {shlex.quote(name)}`"   # somebody may run this as it is
    if earlier(plugin):
        return f"{name} has changed since it was registered. {command} shows the changes and registers it again."
    return f"{name} isn't registered on this computer. {command} registers it."


def add(plugin: Plugin) -> None:
    """Register a plugin. Earlier versions of it stay, because another worktree may still have one."""
    home().mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=home(), prefix=".new-") as tmp:
        new = Path(tmp, "plugin")
        for rel, content in plugin.files.items():
            file = new / SOURCE / rel
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(content)
        origin = {"path": str(plugin.path), "added": date.today().isoformat()}
        (new / ORIGIN).write_text(json.dumps(origin), encoding="utf-8")
        try:
            new.rename(home() / plugin.key)   # in one step, so that nobody runs half a plugin
        except OSError:
            if find(plugin) is None:   # otherwise somebody registered the same one at this moment
                raise


def registered() -> list[Registered]:
    """Every registered plugin, by its path and then by its age."""
    found = []
    for origin in home().glob(f"[!.]*/{ORIGIN}"):
        with contextlib.suppress(OSError, ValueError, KeyError, TypeError):
            data = json.loads(origin.read_text(encoding="utf-8"))
            found.append((origin.stat().st_mtime, Registered(origin.parent, Path(data["path"]), str(data["added"]))))
    return [r for _, r in sorted(found, key=lambda f: (str(f[1].path), f[0]))]


def earlier(plugin: Plugin) -> Registered | None:
    """The version of a plugin that was registered last from the same path."""
    return next((r for r in reversed(registered()) if r.path == plugin.path), None)


def remove(path: Path) -> int:
    """Forget every version of the plugin from this path, and what is there now. Returns how many there were."""
    found = {r.folder for r in registered() if r.path == path}
    with contextlib.suppress(NotAPlugin, OSError):
        if copy := find(read(path)):
            found.add(copy.parent.parent)
    for folder in found:
        shutil.rmtree(folder)
    return len(found)
