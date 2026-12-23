"""The diagnostic model and output formats."""

from __future__ import annotations

import difflib
import hashlib
import json
from collections import Counter
from dataclasses import dataclass, field

ERROR, WARN, OFF = "error", "warn", "off"
LEVELS = (OFF, WARN, ERROR)


@dataclass
class Edit:
    """A replacement of source[start:end] in one file."""

    start: int
    end: int
    replacement: str


@dataclass
class Diagnostic:
    code: str
    file: str                 # relative to the project root
    line: int
    col: int
    message: str
    term: str | None = None
    surface: str | None = None             # the matched text, for phrase-level ignore markers
    details: list[str] = field(default_factory=list)
    ways: list[str] = field(default_factory=list)   # ways out
    edits: list[Edit] = field(default_factory=list)
    context: str = ""
    level: str = WARN
    name: str = ""
    fix: str | None = None                 # the rule's fix class, when the diagnostic carries edits
    group: str | None = None               # report once per group and page, counting the rest
    more: str = "occurrence"               # what the count is of, e.g. "mention"

    @property
    def fingerprint(self) -> str:
        key = "|".join([self.code, self.file, self.term or "", " ".join(self.context.split())])
        return hashlib.sha1(key.encode()).hexdigest()[:16]

    @property
    def sort_key(self) -> tuple:
        return (self.file, self.line, self.col, self.code)

    def to_dict(self) -> dict:
        return {
            "code": self.code, "name": self.name, "level": self.level, "file": self.file, "line": self.line,
            "col": self.col, "term": self.term, "message": self.message, "details": self.details,
            "ways_out": self.ways,
            "fix": None if not self.edits else {
                "class": self.fix, "edits": [{"start": e.start, "end": e.end, "replacement": e.replacement}
                                             for e in self.edits]},
            "fingerprint": self.fingerprint,
        }


def plural(n: int, word: str) -> str:
    return f"{n} {word}{'' if n == 1 else 's'}"


def closest(word: str, choices) -> str | None:
    """The choice a misspelt word was probably meant to be, if one stands out from the rest."""
    scored = sorted(((difflib.SequenceMatcher(None, word, c).ratio(), c) for c in choices), reverse=True)
    if scored and scored[0][0] >= 0.6 and (len(scored) == 1 or scored[1][0] < scored[0][0]):
        return scored[0][1]
    return None


def yaml_problem(e: Exception) -> tuple[int, str]:
    """The 1-based line of a YAML error and what went wrong, without the parser's echo of the text."""
    mark, problem = getattr(e, "problem_mark", None), getattr(e, "problem", None)
    if mark is None or not problem:
        return 1, str(e)
    return mark.line + 1, problem


def summary(diags: list[Diagnostic]) -> str:
    c = Counter(d.level for d in diags)
    return f"{plural(c[ERROR], 'error')}, {plural(c[WARN], 'warning')}"


def _lines(d: Diagnostic, indent: str) -> list[str]:
    out = [f"{indent}{x}" for x in d.details]
    if len(d.ways) == 1:
        out.append(f"{indent}Way out: {d.ways[0]}")
    elif d.ways:
        out.append(f"{indent}Ways out:")
        out += [f"{indent}  - {w}" for w in d.ways]
    return out


def format_text(diags: list[Diagnostic]) -> str:
    out = []
    for d in sorted(diags, key=lambda d: d.sort_key):
        fixable = f" [{d.fix} fix]" if d.edits and d.fix else ""
        out.append(f"{d.file}:{d.line}:{d.col}: {d.level} {d.code} {d.name}: {d.message}{fixable}")
        out += _lines(d, "    ")
    out.append(summary(diags))
    return "\n".join(out)


def format_agent(diags: list[Diagnostic], cap: int = 20) -> str:
    """Errors first, then warnings, each with its ways out. Meant to be read by an agent."""
    ordered = sorted(diags, key=lambda d: (d.level != ERROR, d.sort_key))
    out = []
    for d in ordered[:cap]:
        out.append(f"{d.file}:{d.line}:{d.col} {d.level} {d.code} {d.message}")
        out += _lines(d, "  ")
    if len(ordered) > cap:
        out.append(f"... and {plural(len(ordered) - cap, 'more diagnostic')}. Run `wutt check` to see all of them.")
    return "\n".join(out)


def format_json(diags: list[Diagnostic]) -> str:
    return json.dumps([d.to_dict() for d in sorted(diags, key=lambda d: d.sort_key)], indent=2)


def format_github(diags: list[Diagnostic]) -> str:
    out = []
    for d in sorted(diags, key=lambda d: d.sort_key):
        msg = " ".join([d.message, *d.details]).replace("%", "%25").replace("\n", "%0A")
        kind = "error" if d.level == ERROR else "warning"
        out.append(f"::{kind} file={d.file},line={d.line},col={d.col},title={d.code} {d.name}::{msg}")
    return "\n".join(out)


FORMATTERS = {"text": format_text, "agent": format_agent, "json": format_json, "github": format_github}
