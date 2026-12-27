"""Forms, the wordings that count as a term, and how wutt finds them in a text (ADR 0005 and 0006)."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Literal

import regex
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .text import CODE_SETTINGS, CodeSetting, normalise
from .time_limit import TOO_MUCH, TimeLimit
from .words import is_acronym, variants, zipf

BEFORE, AFTER = r"(?<![\w-])", r"(?![\w]|-\w)"
SHORT_TEXT_TIMEOUT = 0.2   # seconds for a pattern to match a name, an example or a link text
SIMPLIFY = "simplify the pattern: avoid nested quantifiers such as (a+)+"   # the way out if one took longer
ALL_PATTERNS = 5.0         # seconds for all patterns of a glossary, beyond what ordinary ones take
MOST_ADDED = 1_000         # characters that the counts of a pattern may add if they are written out

# What counts in the structure of a pattern: an escaped character, a call such as (?R), flags such as (?i), a set, a
# parenthesis, a count, or any other character
_PARTS = re.compile(r"\\.|(?P<call>\(\?(?:R|\d|&|P>))|(?P<flags>\(\?[\w-]+\))|\[\^?\]?(?:\\.|[^\]\\])*(?:\]|\\?\Z)"
                    r"|\{(?P<count>\d+)(?:,\d*)?\}|.", re.DOTALL)
# Comments, sets in sets and the flags `x` and `V1` can make a parenthesis or a count mean something else. With `x`,
# there may also be spaces and comments inside a call or a count.
_UNUSUAL = re.compile(r"\(\?#|\[\[|\[:|\(\?[a-zA-Z0-9-]*[xV]")
_IGNORED = r"(?:#[^\n]*\n|\s)"
_ANY_CALL = re.compile(rf"\({_IGNORED}*\?{_IGNORED}*(?:R|\d|&|P{_IGNORED}*>)")
_ANY_COUNT = re.compile(rf"\{{((?:\d|{_IGNORED})*)")


class FormSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    text: str | None = None
    pattern: str | None = Field(None, alias="regex")
    detect: Literal["auto", "always", "never"] | None = None
    case: Literal["ignore", "exact"] | None = None
    plural: bool | None = None
    code: CodeSetting = False
    raw: bool = False
    examples: list[str] = []
    counterexamples: list[str] = []

    @model_validator(mode="after")
    def _one_kind(self) -> "FormSpec":
        if (self.text is None) == (self.pattern is None):
            raise ValueError("a form needs exactly one of `text` or `regex`")
        if self.text is not None and not self.text.strip():
            raise ValueError("a form can't be empty")
        if self.text is not None and (self.examples or self.counterexamples or self.raw):
            raise ValueError("`examples`, `counterexamples` and `raw` apply to regex forms only")
        return self


@dataclass(eq=False)
class CompiledForm:
    """A form or rejected form, resolved and compiled."""

    term: str
    reject: bool
    index: int                    # position in `forms` or `reject`; -1 for the name
    source: str                   # the literal or the pattern as written
    literal: str | None
    pattern: Any                  # compiled `regex` pattern, with boundaries unless `raw`
    detect: bool
    exact: bool
    plural: bool
    code: CodeSetting
    examples: list[str] = field(default_factory=list)
    counterexamples: list[str] = field(default_factory=list)
    line: int = 1
    error: str | None = None
    undetected: str = ""          # why `detect` is false
    time: TimeLimit = field(default_factory=lambda: TimeLimit(ALL_PATTERNS))   # shared with the rest of the glossary

    @property
    def written(self) -> str:
        """The form for a message: the text itself, or a regular expression between slashes."""
        return f"/{self.source}/" if self.literal is None else self.source

    def fullmatch(self, text: str) -> bool:
        """Whether a regular expression matches all of a text. Raises one of TOO_MUCH if that takes too long."""
        return self.time.run(self, self.pattern.fullmatch, text, SHORT_TEXT_TIMEOUT) is not None

    def matches(self, text: str) -> bool | None:
        """Whether the form matches anywhere in `text`, used for tests and cross-checks. None if a pattern took too
        long to tell."""
        if self.error:
            return False
        if self.pattern is not None:
            try:
                return self.time.run(self, self.pattern.search, text, SHORT_TEXT_TIMEOUT) is not None
            except TOO_MUCH:
                return None
        return bool(_Literals([(v, self.exact, (self, p)) for v, p in variants(self.literal or "", self.plural)])
                    .find(normalise(text)))


def compile_form(term_id: str, spec: FormSpec, index: int, reject: bool, line: int,
                 common_word_zipf: float, time: TimeLimit | None = None) -> CompiledForm:
    if spec.text is not None:
        return _compile_text(term_id, spec, spec.text, index, reject, line, common_word_zipf)
    return _compile_regex(term_id, spec, spec.pattern or "", index, reject, line, time or TimeLimit(ALL_PATTERNS))


def _compile_text(term_id: str, spec: FormSpec, written: str, index: int, reject: bool, line: int,
                  common_word_zipf: float) -> CompiledForm:
    text = normalise(written)
    exact = (spec.case or ("exact" if is_acronym(text) else "ignore")) == "exact"
    detect = spec.detect or ("always" if reject else "auto")
    undetected = "has `detect: never`" if detect == "never" else ""
    # Inline code is deliberate, so a form that counts only there is always looked for.
    if (detect == "auto" and spec.code != "only" and " " not in text and not (exact and is_acronym(text))
            and zipf(text) >= common_word_zipf):
        undetected = (f"is a common English word: {zipf(text):.1f} on the Zipf scale, and the limit is "
                      f"{common_word_zipf}")
    return CompiledForm(term_id, reject, index, source=written, literal=text, pattern=None, detect=not undetected,
                        exact=exact, plural=spec.plural is not False, code=spec.code, line=line, undetected=undetected)


def _compile_regex(term_id: str, spec: FormSpec, written: str, index: int, reject: bool, line: int,
                   time: TimeLimit) -> CompiledForm:
    exact, detect = spec.case == "exact", spec.detect != "never"
    form = CompiledForm(term_id, reject, index, source=written, literal=None, pattern=None, detect=detect, exact=exact,
                        plural=False, code=spec.code, examples=list(spec.examples),
                        counterexamples=list(spec.counterexamples), line=line,
                        undetected="" if detect else "has `detect: never`", time=time)
    body = written if spec.raw else f"{BEFORE}(?:{written}){AFTER}"
    form.error = _why_unsafe(written)
    if form.error:
        return form
    try:
        alone = regex.compile(written)   # first, because the parentheses around it can complete it: `a)|(b`
        form.pattern = regex.compile(body, 0 if exact else regex.IGNORECASE)
    except RecursionError:
        form.error = "the pattern is nested too deeply"
        return form
    except Exception as e:   # not only `regex.error`: contradictory flags are a ValueError
        form.error = f"the pattern doesn't compile: {e}"
        return form
    try:
        if any(time.run(form, find, "", SHORT_TEXT_TIMEOUT) for find in (form.pattern.search, alone.fullmatch)):
            form.error = "the pattern matches the empty string"
    except TOO_MUCH:
        form.error = "the pattern takes too long even on an empty text"
    return form


def _why_unsafe(pattern: str) -> str | None:
    """What is wrong with a pattern that mustn't even be compiled, or tried on a text."""
    if _ANY_CALL.search(pattern) if _UNUSUAL.search(pattern) else any(m["call"] for m in _PARTS.finditer(pattern)):
        return "wutt allows no calls such as (?R), because a pattern that calls itself can use up the memory"
    return "counts such as {9} repeat too much of the pattern" if _repeats_too_much(pattern) else None


def _repeats_too_much(pattern: str) -> bool:
    """Whether the counts of a pattern make it too long to compile.

    `regex` writes the smallest number of repeats out, so `(?:a{99}){99}` becomes 9801 times `a`. That has no time
    limit, and a hundred characters can take gigabytes. So this must never find less than `regex` writes out. In a
    pattern that is unusual enough to be misread, it takes every count for nested.
    """
    if _UNUSUAL.search(pattern):
        size = len(pattern)
        for m in _ANY_COUNT.finditer(pattern):
            size *= max(_number(re.sub(_IGNORED, "", m[1])), 1)
            if size > len(pattern) + MOST_ADDED:
                return True
        return False
    sizes, last = [0], 0   # of each open group, and of the part before a count
    for m in _PARTS.finditer(pattern):
        if m["count"]:
            added = last * max(_number(m["count"]) - 1, 0)
            sizes[-1] += added
            last += added
        elif m["flags"]:   # a count after them belongs to the part before them
            last = max(last, 1)
            sizes[-1] += 1
        elif m[0] == "(":
            sizes.append(0)
        elif m[0] == ")" and len(sizes) > 1:
            last = sizes.pop() + 1
            sizes[-1] += last
        elif m[0] not in "?*+":   # these belong to the part before them
            last = 1
            sizes[-1] += 1
        if sizes[-1] > len(pattern) + MOST_ADDED:
            return True
    return False


def _number(digits: str) -> int:
    """A count, or a smaller number that is too large as well: Python refuses to read thousands of digits."""
    return int(digits.lstrip("0")[:7] or 0)


@dataclass
class Hit:
    start: int
    end: int
    form: CompiledForm
    plural: bool = False


class _Literals:
    """Leftmost-longest matching of many literal phrases, each case-insensitive or exact."""

    def __init__(self, items: list[tuple[str, bool, Any]]):
        exact: dict[str, Any] = {}
        any_case: dict[str, Any] = {}   # by the phrase in lower case
        for text, is_exact, payload in items:
            if text := normalise(text):
                exact.setdefault(text, payload) if is_exact else any_case.setdefault(text.lower(), payload)
        self._exact, self._exact_pattern = exact, self._compile(exact, 0)
        self._any_case, self._any_case_pattern = any_case, self._compile(any_case, re.IGNORECASE)

    @staticmethod
    def _compile(phrases: dict, flags: int) -> re.Pattern | None:
        if not phrases:
            return None
        longest_first = "|".join(re.escape(p) for p in sorted(phrases, key=len, reverse=True))
        return re.compile(f"{BEFORE}(?:{longest_first}){AFTER}", flags)

    def __bool__(self) -> bool:
        return bool(self._exact or self._any_case)

    def find(self, text: str) -> list[tuple[int, int, Any]]:
        hits = []
        if self._any_case_pattern:
            hits += [(m.start(), m.end(), self._any_case.get(m.group().lower()))
                     for m in self._any_case_pattern.finditer(text)]
        if self._exact_pattern:
            hits += [(m.start(), m.end(), self._exact[m.group()]) for m in self._exact_pattern.finditer(text)]
        return [h for h in hits if h[2] is not None]   # some letters have a lower case that isn't in the table


def _leftmost_longest(hits: list[Hit]) -> list[Hit]:
    hits.sort(key=lambda h: (h.start, h.start - h.end))
    out, last = [], -1
    for h in hits:
        if h.start >= last:
            out.append(h)
            last = h.end
    return out


class Matcher:
    """Finds forms in the text views of a block. A view blanks out what a form shouldn't see."""

    def __init__(self, forms: list[CompiledForm], timeout: float):
        self.timeout = timeout
        self.timeouts: list[tuple[CompiledForm, str]] = []
        self.literals: dict[tuple[CodeSetting, bool], _Literals] = {}
        for code in CODE_SETTINGS:
            for detected_only in (False, True):
                items = [(v, f.exact, (f, plural)) for f in forms
                         if f.literal is not None and f.code == code and (f.detect or not detected_only)
                         for v, plural in variants(f.literal, f.plural)]
                self.literals[(code, detected_only)] = _Literals(items)
        self.regexes = [f for f in forms if f.pattern is not None and not f.error]

    def find(self, view: Callable[[CodeSetting], str], detected_only: bool, lo: int = 0, hi: int | None = None,
             where: str = "") -> list[Hit]:
        hits: list[Hit] = []
        for code in CODE_SETTINGS:
            literals = self.literals[(code, detected_only)]
            if not literals:
                continue   # building a view costs more than looking through it
            for s, e, (form, plural) in literals.find(view(code)[lo:hi]):
                hits.append(Hit(lo + s, lo + e, form, plural))
        for form in self.regexes:
            if detected_only and not form.detect:
                continue
            def spans(text: str, timeout: float, pattern=form.pattern) -> list[tuple[int, int]]:
                return [m.span() for m in pattern.finditer(text, timeout=timeout)]
            try:
                found = form.time.run(form, spans, view(form.code)[lo:hi], self.timeout)
                hits += [Hit(lo + s, lo + e, form) for s, e in found if e > s]
            except TOO_MUCH:
                self.timeouts.append((form, where))
        return _leftmost_longest(hits)


def text_view(text: str) -> Callable[[CodeSetting], str]:
    """A view function for plain text that has no code or links, e.g. link text or a summary."""
    return lambda code: text
