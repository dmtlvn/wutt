"""YAML files with the line of every key, so that a problem in one can say where it is."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ruamel.yaml import YAML

from . import files

LEVELS = 3   # how deep to note lines: per-file-rules, a pattern and a rule


class YamlError(Exception):
    def __init__(self, line: int, problem: str):
        super().__init__(problem)
        self.line = line
        self.problem = problem


def load(path: Path) -> tuple[Any, dict[str, int]]:
    """What a file says, as ordinary Python values, and the line of each key and list item, such as `rules.O101`."""
    try:
        data = YAML(typ="rt").load(files.read(path))
    except Exception as e:   # also a file that isn't UTF-8
        raise YamlError(*yaml_problem(e)) from e
    return _plain(data), _key_lines(data, LEVELS)


def yaml_problem(e: Exception) -> tuple[int, str]:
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
