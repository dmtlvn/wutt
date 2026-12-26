"""Loads the rules that a project adds to the built-in ones, from its files and from packages (ADR 0028 and 0029).

It gets the registered copy of each file (ADR 0044), with the place of the original for messages.
"""

from __future__ import annotations

import hashlib
import importlib.util
import os
import re
import sys
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from functools import cache
from importlib.metadata import entry_points
from pathlib import Path
from types import ModuleType

from .rules import Rule, RuleSet, built_in, declared, named_in, original

ENTRY_POINTS = "wutt.rules"


class NoSuchPackage(Exception):
    """The settings name a package that isn't installed, or that has no rules."""


@dataclass
class _Changes:
    """What the plugins of a project changed in Python itself. Modules go by the first part of their name."""
    before: set[str]       # the modules that were there already
    with_rules: set[str]   # those that declared rules
    path: set[str]         # what the plugins added to `sys.path`


_last = _Changes(set(), set(), set())


def load(files: Mapping[Path, Path], packages: Iterable[str] = (), missing: Iterable[str] = ()) -> RuleSet:
    """The built-in rules and those of a project.

    `files` has the copy of each plugin and its original, and `missing` says which plugins had to be left out.
    """
    built = built_in()   # first, so that these are never taken for rules of a plugin that imports them
    own = _run(tuple(files.items()), tuple(packages))
    return RuleSet(dict.fromkeys([*built, *own]), files, missing)


@cache
def _run(files: tuple[tuple[Path, Path], ...], packages: tuple[str, ...]) -> list[type[Rule]]:
    """The rules of one project's plugins, which run again only after one has changed and so has another copy.

    They run together, because one may import another.
    """
    global _last
    _forget(_last)
    before, path, start = {_top(name) for name in sys.modules}, set(sys.path), len(declared)
    try:
        named = [r for file, _ in files for r in named_in(_run_file(file))]
        for package in packages:
            named += _run_package(package, start)
        return _without_copies([*declared[start:], *named], dict(files))
    finally:
        _last = _Changes(before, {_top(r.__module__) for r in declared[start:]}, set(sys.path) - path)


def _forget(last: _Changes) -> None:
    """Let Python run the modules again that the plugins of the last project imported.

    It runs a module only once. The next project may have another version of it, as two worktrees do, and a module that
    doesn't run declares no rules. Installed modules without rules stay, because some can't run twice.
    """
    folders = {os.path.abspath(p) for p in last.path}
    ours = {name for name, module in list(sys.modules.items())
            if "." not in name and name not in last.before and (name in last.with_rules or _found_in(module) & folders)}
    for name in list(sys.modules):
        if _top(name) in ours:
            del sys.modules[name]
    sys.path[:] = [p for p in sys.path if p not in last.path]


def _top(name: str) -> str:
    return name.partition(".")[0]


def _found_in(module: ModuleType) -> set[str]:
    """The folders on Python's path that a module or a package comes from."""
    spec = getattr(module, "__spec__", None)
    places = [*(spec.submodule_search_locations or [spec.origin])] if spec else []
    return {os.path.dirname(p) for p in places if p}


def _run_file(path: Path) -> ModuleType:
    name = f"wutt_plugin_{path.stem}_{hashlib.sha1(str(path).encode()).hexdigest()[:8]}"   # two may share a stem
    inside = [str(path)] if path.is_dir() else None
    spec = importlib.util.spec_from_file_location(name, path / "__init__.py" if inside else path,
                                                  submodule_search_locations=inside)
    if spec is None or spec.loader is None:
        raise ImportError(f"can't load plugin {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module   # Python and pydantic look there for a class's source and for the types it names
    try:
        spec.loader.exec_module(module)
    except BaseException:
        for loaded in [m for m in sys.modules if _top(m) == name]:
            del sys.modules[loaded]
        raise
    return module


def _run_package(package: str, start: int) -> list[type[Rule]]:
    """The rules that the entry points of a package name. Those that it declares are in `declared`, from `start` on."""
    entries = [e for e in entry_points(group=ENTRY_POINTS) if e.dist and _same(e.dist.name, package)]
    if not entries:
        raise NoSuchPackage(f"no installed package called '{package}' has rules for wutt. A file needs a path, "
                            "such as tools/rules.py.")
    already = len(declared)
    named = [r for e in entries for r in named_in(e.load())]
    own = {_top(e.module) for e in entries}   # a plugin may have imported the package before
    if not (named or declared[already:] or any(_top(r.__module__) in own for r in declared[start:])):
        raise NoSuchPackage(f"the package '{package}' brings no rules, although its '{ENTRY_POINTS}' entry point names "
                            f"{' and '.join(e.value for e in entries)}.")
    return named


def _same(a: str, b: str) -> bool:
    """Whether two spellings name the same package: pip takes `My_Rules` for `my-rules`."""
    return re.sub(r"[-_.]+", "-", a).lower() == re.sub(r"[-_.]+", "-", b).lower()


def _without_copies(found: list[type[Rule]], originals: Mapping[Path, Path]) -> list[type[Rule]]:
    """Leave out the second of two rules that are the same class of the same file.

    There are two if the settings list a file that another plugin imports: Python runs it under two names.
    """
    first: dict[tuple[str, str, str], type[Rule]] = {}
    return [r for r in dict.fromkeys(found)
            if first.setdefault((_file_of(r, originals), r.__qualname__, r.code), r).__module__ == r.__module__]


def _file_of(rule: type[Rule], originals: Mapping[Path, Path]) -> str:
    path = getattr(sys.modules.get(rule.__module__), "__file__", None)
    return os.path.realpath(original(Path(path), originals)) if path else rule.__module__
