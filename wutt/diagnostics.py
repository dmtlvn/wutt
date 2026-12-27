"""The diagnostic model and output formats."""

from __future__ import annotations

import difflib
import hashlib
import json
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from functools import partial
from typing import TYPE_CHECKING, Literal

from .text import LONGEST, one_line

if TYPE_CHECKING:
    from .facts import Facts

GITHUB_ESCAPES = {"%": "%25", "\r": "%0D", "\n": "%0A", ":": "%3A", ",": "%2C"}   # in a property of a workflow command
JSON_VERSION = 1   # of the output of `check` and `export`; a new one means that something was removed or changed
Level = Literal["off", "warn", "error"]
FixKind = Literal["safe", "unsafe"]
OFF: Level = "off"
WARN: Level = "warn"
ERROR: Level = "error"
LEVELS: tuple[Level, ...] = (OFF, WARN, ERROR)


@dataclass
class Edit:
    """A replacement of source[start:end] in one file."""

    start: int
    end: int
    replacement: str


def replace_spans(source: str, edits: Iterable[Edit]) -> str:
    """Apply edits that don't overlap. Of several for the same span, only one counts."""
    spans = {(e.start, e.end): e.replacement for e in edits}
    for start, end in sorted(spans, reverse=True):   # from the end, so that the other positions stay right
        source = source[:start] + spans[start, end] + source[end:]
    return source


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
    level: Level = WARN
    name: str = ""
    fix: FixKind | None = None             # the kind of the rule's fixes, when the diagnostic carries edits
    group: str | None = None               # report once per group and page, counting the rest
    more: str = "occurrence"               # what the count is of, e.g. "mention"

    @property
    def fingerprint(self) -> str:
        key = "|".join([self.code, self.file, self.term or "", " ".join(self.context.split())])
        # A YAML escape such as "\\ud800", or a file name on Linux, can hold what isn't valid Unicode.
        return hashlib.sha1(key.encode(errors="backslashreplace")).hexdigest()[:16]

    @property
    def sort_key(self) -> tuple:
        return (self.file, self.line, self.col, self.code)

    def to_dict(self, position: Callable[[int], tuple[int, int]]) -> dict:
        """The diagnostic for JSON. `position` gives the line and the column of an offset in its file."""
        def place(e: Edit) -> dict:
            (line, col), (end_line, end_col) = position(e.start), position(e.end)
            return {"line": line, "col": col, "end_line": end_line, "end_col": end_col, "replacement": e.replacement}
        return {
            "code": self.code, "name": self.name, "level": self.level, "file": self.file, "line": self.line,
            "col": self.col, "term": self.term, "message": self.message, "details": self.details,
            "ways_out": self.ways,
            "fix": None if not self.edits else {"class": self.fix, "edits": [place(e) for e in self.edits]},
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


def summary(diags: list[Diagnostic]) -> str:
    c = Counter(d.level for d in diags)
    return f"{plural(c[ERROR], 'error')}, {plural(c[WARN], 'warning')}"


def _lines(d: Diagnostic, indent: str) -> list[str]:
    ways = [one_line(w, LONGEST) for w in d.ways]
    out = [f"{indent}{one_line(x, LONGEST)}" for x in d.details]
    if len(ways) == 1:
        out.append(f"{indent}Way out: {ways[0]}")
    elif ways:
        out.append(f"{indent}Ways out:")
        out += [f"{indent}  - {w}" for w in ways]
    return out


def format_text(diags: list[Diagnostic], facts: Facts) -> str:
    out = []
    for d in sorted(diags, key=lambda d: d.sort_key):
        fixable = f" [{d.fix} fix]" if d.edits and d.fix else ""
        out.append(f"{one_line(d.file)}:{d.line}:{d.col}: {d.level} {d.code} {d.name}: "
                   f"{one_line(d.message, LONGEST)}{fixable}")
        out += _lines(d, "    ")
    # The counts show at once when wutt looked in the wrong place.
    out.append(f"{summary(diags)} ({plural(len(facts.pages), 'page')}, {plural(len(facts.terms), 'term')})")
    return "\n".join(out)


def format_agent(diags: list[Diagnostic], cap: int = 20) -> str:
    """Errors first, then warnings, each with its ways out. Meant to be read by an agent."""
    ordered = sorted(diags, key=lambda d: (d.level != ERROR, d.sort_key))
    out = []
    for d in ordered[:cap]:
        out.append(f"{one_line(d.file)}:{d.line}:{d.col} {d.level} {d.code} {one_line(d.message, LONGEST)}")
        out += _lines(d, "  ")
    if len(ordered) > cap:
        out.append(f"... and {plural(len(ordered) - cap, 'more diagnostic')}. Run `wutt check` to see all of them.")
    return "\n".join(out)


def format_json(diags: list[Diagnostic], facts: Facts) -> str:
    return json.dumps({"version": JSON_VERSION, "pages": len(facts.pages), "terms": len(facts.terms),
                       "diagnostics": [d.to_dict(partial(facts.position, d.file))
                                       for d in sorted(diags, key=lambda d: d.sort_key)]}, indent=2)


def format_github(diags: list[Diagnostic], facts: Facts) -> str:
    out = []
    for d in sorted(diags, key=lambda d: d.sort_key):
        msg = " ".join(one_line(x, LONGEST) for x in [d.message, *d.details]).replace("%", "%25")
        kind = "error" if d.level == ERROR else "warning"
        file = "".join(GITHUB_ESCAPES.get(c, c) for c in d.file)   # exact, or GitHub can't place it
        out.append(f"::{kind} file={file},line={d.line},col={d.col},title={d.code} {d.name}::{msg}")
    return "\n".join(out)


FORMATTERS: dict[str, Callable[[list[Diagnostic], Facts], str]] = {
    "text": format_text, "agent": lambda diags, facts: format_agent(diags), "json": format_json,
    "github": format_github}
