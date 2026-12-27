"""YAML files with the line of every key, so that a problem in one can say where it is."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ruamel.yaml import YAML

from . import files

LEVELS = 3        # how deep to note lines: per-file-rules, a pattern and a rule
SLACK = 10_000    # how much aliases may add to a file, in values and characters


class YamlError(Exception):
    def __init__(self, line: int, problem: str):
        super().__init__(problem)
        self.line = line
        self.problem = problem


def load(path: Path) -> tuple[Any, dict[str, int]]:
    """What a file says, as ordinary Python values, and the line of each key and list item, such as `rules.O101`."""
    try:
        text = files.read(path)
    except (OSError, UnicodeDecodeError) as e:
        raise YamlError(1, str(e)) from e
    return parse(text)


def parse(text: str) -> tuple[Any, dict[str, int]]:
    """The same for a text."""
    try:
        data = YAML(typ="rt").load(text)
    except Exception as e:
        raise YamlError(*_problem(e)) from e
    # Without aliases, each value and each character takes up at least one character of the file.
    if _is_larger(data, 2 * len(text) + SLACK):
        raise YamlError(1, "aliases such as `*a` repeat too much of it")
    return _plain(data), _key_lines(data, LEVELS)


def _is_larger(data: Any, limit: int) -> bool:
    """Whether a file has more values and characters than this, if each alias is replaced by what it stands for.

    An alias costs nothing to load, but everything after that sees the whole value each time. A few lines of aliases of
    aliases can stand for gigabytes.
    """
    size, waiting = 0, [data]
    while waiting:
        node = waiting.pop()
        size += 1
        if isinstance(node, str):
            size += len(node)
        elif isinstance(node, dict):
            size += sum(len(str(key)) for key in node)
            waiting += node.values()
        elif isinstance(node, list):
            waiting += node
        if size > limit:
            return True
    return False


def _problem(e: Exception) -> tuple[int, str]:
    """The 1-based line of a YAML error and what went wrong, without the parser's echo of the text."""
    mark, problem = getattr(e, "problem_mark", None), getattr(e, "problem", None)
    if mark is None or not problem:
        return 1, str(e)
    return mark.line + 1, problem


def _plain(node: Any) -> Any:
    if isinstance(node, dict):
        return {str(k): _plain(v) for k, v in node.items()}
    if isinstance(node, list):
        return [_plain(v) for v in node]
    if isinstance(node, str):
        return str(node)
    return node


def _key_lines(node: Any, levels: int, prefix: str = "") -> dict[str, int]:
    if not levels or not isinstance(node, dict | list):
        return {}
    positions = getattr(getattr(node, "lc", None), "data", None) or {}   # none for a key that `<<` brings in
    lines: dict[str, int] = {}
    for key, value in node.items() if isinstance(node, dict) else enumerate(node):
        if key in positions:
            lines[f"{prefix}{key}"] = positions[key][0] + 1
        lines |= _key_lines(value, levels - 1, f"{prefix}{key}.")
    return lines
