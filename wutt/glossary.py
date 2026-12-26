"""The glossary: term entries, their forms, and the matchers built from them (ADR 0003, 0005 and 0006)."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from importlib.metadata import version
from pathlib import Path
from typing import Any, Literal

import regex
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator, model_validator
from ruamel.yaml import YAML

from . import __version__, files
from .diagnostics import yaml_problem

ENTRY_FILES = (".yaml", ".yml")
TERM_ID = re.compile(r"^[a-z0-9][a-z0-9_.-]*$")
GAP = "\0"  # stands in for text a view leaves out, so no form matches across it
BEFORE, AFTER = r"(?<![\w-])", r"(?![\w]|-\w)"


class FormSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)
    text: str | None = None
    pattern: str | None = Field(None, alias="regex")
    detect: Literal["auto", "always", "never"] | None = None
    case: Literal["ignore", "exact"] | None = None
    plural: bool | None = None
    code: bool | Literal["only"] = False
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


def _or_plain_text(schema: dict[str, Any]) -> None:
    """In the schema, too, a plain string is a form."""
    schema["items"] = {"anyOf": [{"type": "string"}, schema["items"]]}


class Entry(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str
    summary: str
    forms: list[FormSpec] = Field([], json_schema_extra=_or_plain_text)
    reject: list[FormSpec] = Field([], json_schema_extra=_or_plain_text)
    deprecated: bool | str = False

    @field_validator("forms", "reject", mode="before")
    @classmethod
    def _literals(cls, v: Any) -> Any:
        return [{"text": x} if isinstance(x, str) else x for x in v] if isinstance(v, list) else v

    @field_validator("name", "summary")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("can't be empty")
        return v

    @field_validator("deprecated")
    @classmethod
    def _deprecated_id(cls, v: bool | str) -> bool | str:
        if isinstance(v, str) and not TERM_ID.match(v):
            raise ValueError(f"'{v}' is not a term ID")
        return v


def normalise(text: str) -> str:
    text = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return " ".join(text.split())


def is_acronym(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return len(letters) >= 2 and all(c.isupper() for c in letters)


# -- plurals ---------------------------------------------------------------------

_ENGINES: tuple | None = None
_PLURALS: dict[str, list[str]] = {}  # word -> plurals; persisted, because importing inflect takes a second
_PLURALS_DIRTY = False


def _engines() -> tuple:
    global _ENGINES
    if _ENGINES is None:
        import inflect
        classical = inflect.engine()
        classical.classical(ancient=True)
        _ENGINES = (inflect.engine(), classical)
    return _ENGINES


def plurals(word: str) -> tuple[str, ...]:
    """Regular and classical plurals of one word ("index" gives "indexes" and "indices")."""
    global _PLURALS_DIRTY
    if not word[:1].isalpha():
        return ()
    if is_acronym(word):
        return (word + "s",)
    if word not in _PLURALS:
        out: list[str] = []
        for engine in _engines():
            try:
                p = engine.plural_noun(word)
            except Exception:  # noqa: S112 - inflect raises many kinds of error on odd words; they get no plural
                continue
            if p and p != word and p not in out:
                out.append(p)
        _PLURALS[word] = out
        _PLURALS_DIRTY = True
    return tuple(_PLURALS[word])


_ZIPF: dict[str, float] = {}  # word -> English frequency; persisted, so that a hook needn't read the word list
_ZIPF_DIRTY = False


def zipf(word: str) -> float:
    global _ZIPF_DIRTY
    if word not in _ZIPF:
        from . import frequency
        _ZIPF[word] = frequency.zipf(word)
        _ZIPF_DIRTY = True
    return _ZIPF[word]


def variants(text: str, plural: bool) -> list[tuple[str, bool]]:
    """The literal itself and the plurals of its last word, each flagged as plural or not."""
    out = [(text, False)]
    if plural:
        head, _, last = text.rpartition(" ")
        out += [((head + " " + p).strip(), True) for p in plurals(last)]
    return out


def _word_sources() -> str:
    """What the answers in the word cache come from: with other versions, they may be different."""
    return f"wutt {__version__}, inflect {version('inflect')}"


def _load_word_cache(root: Path) -> None:
    data = files.read_cache(root, "words.json")
    try:
        if data["for"] != _word_sources():
            return
        _PLURALS.update(data.get("plurals", {}))
        _ZIPF.update(data.get("zipf", {}))
    except (AttributeError, KeyError, TypeError, ValueError):   # no cache yet, or not one that wutt wrote
        pass


def _save_word_cache(root: Path) -> None:
    global _PLURALS_DIRTY, _ZIPF_DIRTY
    if not (_PLURALS_DIRTY or _ZIPF_DIRTY):
        return
    try:
        files.write_cache(root, "words.json", {"for": _word_sources(), "plurals": _PLURALS, "zipf": _ZIPF})
        _PLURALS_DIRTY = _ZIPF_DIRTY = False
    except OSError:
        pass


# -- compiled forms and matching ---------------------------------------------------


@dataclass(eq=False)
class CForm:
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
    code: bool | str
    examples: list[str] = field(default_factory=list)
    counterexamples: list[str] = field(default_factory=list)
    line: int = 1
    error: str | None = None
    undetected: str = ""          # why `detect` is false

    @property
    def is_regex(self) -> bool:
        return self.literal is None

    def matches(self, text: str) -> bool:
        """Whether the form matches anywhere in `text`, used for tests and cross-checks."""
        if self.error:
            return False
        if self.pattern is not None:
            try:
                return self.pattern.search(text, timeout=0.2) is not None
            except TimeoutError:
                return False
        return bool(_Literals([(v, self.exact, (self, p)) for v, p in variants(self.literal or "", self.plural)])
                    .find(normalise(text)))


@dataclass
class Hit:
    start: int
    end: int
    form: CForm
    plural: bool = False


class _Literals:
    """Leftmost-longest matching of many literal phrases, each case-insensitive or exact."""

    def __init__(self, items: list[tuple[str, bool, Any]]):
        self.ci: dict[str, Any] = {}
        self.cs: dict[str, Any] = {}
        for text, exact, payload in items:
            text = normalise(text)
            if text:
                (self.cs.setdefault(text, payload) if exact else self.ci.setdefault(text.lower(), payload))
        self._ci = self._compile(self.ci, re.IGNORECASE)
        self._cs = self._compile(self.cs, 0)

    @staticmethod
    def _compile(table: dict, flags: int) -> re.Pattern | None:
        if not table:
            return None
        alts = "|".join(re.escape(p) for p in sorted(table, key=len, reverse=True))
        return re.compile(f"{BEFORE}(?:{alts}){AFTER}", flags)

    def __bool__(self) -> bool:
        return bool(self.ci or self.cs)

    def find(self, text: str) -> list[tuple[int, int, Any]]:
        hits = []
        if self._ci:
            hits += [(m.start(), m.end(), self.ci.get(m.group().lower())) for m in self._ci.finditer(text)]
        if self._cs:
            hits += [(m.start(), m.end(), self.cs[m.group()]) for m in self._cs.finditer(text)]
        return [h for h in hits if h[2] is not None]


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

    def __init__(self, forms: list[CForm], timeout: float):
        self.timeout = timeout
        self.timeouts: list[tuple[CForm, str]] = []
        self.literals: dict[tuple[Any, bool], _Literals] = {}
        for code in (False, True, "only"):
            for detected_only in (False, True):
                items = [(v, f.exact, (f, plural)) for f in forms
                         if f.literal is not None and f.code == code and (f.detect or not detected_only)
                         for v, plural in variants(f.literal, f.plural)]
                self.literals[(code, detected_only)] = _Literals(items)
        self.regexes = [f for f in forms if f.pattern is not None and not f.error]

    def find(self, view: Callable[[Any], str], detected_only: bool, lo: int = 0, hi: int | None = None,
             where: str = "") -> list[Hit]:
        hits: list[Hit] = []
        for code in (False, True, "only"):
            literals = self.literals[(code, detected_only)]
            if not literals:
                continue   # building a view costs more than looking through it
            for s, e, (form, plural) in literals.find(view(code)[lo:hi]):
                hits.append(Hit(lo + s, lo + e, form, plural))
        for form in self.regexes:
            if detected_only and not form.detect:
                continue
            text = view(form.code)[lo:hi]
            try:
                found = form.pattern.finditer(text, timeout=self.timeout)
                hits += [Hit(lo + m.start(), lo + m.end(), form) for m in found if m.end() > m.start()]
            except TimeoutError:
                self.timeouts.append((form, where))
        return _leftmost_longest(hits)


def text_view(text: str) -> Callable[[Any], str]:
    """A view function for plain text that has no code or links, e.g. link text or a summary."""
    return lambda code: text


# -- terms -------------------------------------------------------------------------


@dataclass(eq=False)
class Term:
    id: str
    entry: Entry
    path: Path
    rel: str
    key_lines: dict[str, int]
    forms: list[CForm] = field(default_factory=list)
    rejects: list[CForm] = field(default_factory=list)
    _own: Matcher | None = None

    @property
    def name(self) -> str:
        return normalise(self.entry.name)

    @property
    def summary(self) -> str:
        return normalise(self.entry.summary)

    @property
    def deprecated(self) -> bool:
        return self.entry.deprecated is not False

    @property
    def replaced_by(self) -> str | None:
        d = self.entry.deprecated
        return d if isinstance(d, str) else None

    @property
    def detected(self) -> bool:
        """Whether wutt looks for the term in plain text, by at least one of its forms."""
        return any(f.detect for f in self.forms)

    def line(self, key: str) -> int:
        return self.key_lines.get(key, 1)

    def contains_form(self, text: str) -> bool:
        if self._own is None:
            self._own = Matcher(self.forms, timeout=0.2)
        return bool(self._own.find(text_view(normalise(text)), detected_only=False))

    def canonical(self, plural: bool = False) -> str:
        if plural:
            v = variants(self.name, True)
            if len(v) > 1:
                return v[1][0]
        return self.name


@dataclass
class Problem:
    """A problem found while loading the glossary, reported by a G rule."""

    code: str
    rel: str
    line: int
    message: str
    term: str | None = None


def _compile(term_id: str, spec: FormSpec, index: int, reject: bool, line: int, threshold: float) -> CForm:
    if spec.text is not None:
        text = normalise(spec.text)
        exact = (spec.case or ("exact" if is_acronym(text) else "ignore")) == "exact"
        detect = spec.detect or ("always" if reject else "auto")
        why = "has `detect: never`"
        if detect == "auto":  # inline code is deliberate, so a code-only form is always looked for
            detected = (spec.code == "only" or len(text.split()) > 1 or (exact and is_acronym(text))
                        or zipf(text) < threshold)
            why = f"is a common English word: {zipf(text):.1f} on the Zipf scale, and the limit is {threshold}"
        else:
            detected = detect == "always"
        return CForm(term_id, reject, index, spec.text, text, None, detected,
                     exact, spec.plural if spec.plural is not None else True, spec.code, line=line,
                     undetected="" if detected else why)
    exact, written = spec.case == "exact", spec.pattern or ""
    form = CForm(term_id, reject, index, written, None, None, (spec.detect or "always") != "never",
                 exact, False, spec.code, list(spec.examples), list(spec.counterexamples), line=line,
                 undetected="has `detect: never`" if spec.detect == "never" else "")
    body = written if spec.raw else f"{BEFORE}(?:{written}){AFTER}"
    try:
        form.pattern = regex.compile(body, 0 if exact else regex.IGNORECASE)
    except regex.error as e:
        form.error = f"the pattern doesn't compile: {e}"
        return form
    if form.pattern.search("") is not None or regex.compile(written).fullmatch("") is not None:
        form.error = "the pattern matches the empty string"
    return form


class Glossary:
    def __init__(self, terms: dict[str, Term], problems: list[Problem], zipf: float, timeout: float):
        self.terms = terms
        self.problems = problems
        for t in terms.values():
            e = t.entry
            name = _compile(t.id, FormSpec.model_validate({"text": e.name}), -1, False, t.line("name"), zipf)
            t.forms = [name] + [_compile(t.id, f, i, False, _item_line(t, "forms", i), zipf)
                                for i, f in enumerate(e.forms)]
            t.rejects = [_compile(t.id, f, i, True, _item_line(t, "reject", i), zipf) for i, f in enumerate(e.reject)]
        self.forms = Matcher([f for t in terms.values() for f in t.forms], timeout)
        self.rejects = Matcher([f for t in terms.values() for f in t.rejects], timeout)

    def all_forms(self) -> list[CForm]:
        return [f for t in self.terms.values() for f in (*t.forms, *t.rejects)]


def _item_line(t: Term, key: str, index: int) -> int:
    return t.key_lines.get(f"{key}.{index}", t.line(key))


def _key_lines(data: Any) -> dict[str, int]:
    out: dict[str, int] = {}
    try:
        for k in data:
            out[str(k)] = data.lc.key(k)[0] + 1
            value = data[k]
            positions = getattr(value, "lc", None)
            if isinstance(value, list) and positions:
                for i in range(len(value)):
                    out[f"{k}.{i}"] = positions.item(i)[0] + 1
    except Exception:  # noqa: S110 - only positions are lost, and `line` falls back to 1
        pass
    return out


def _has_surrogates(value) -> bool:
    if isinstance(value, str):
        return any("\ud800" <= c <= "\udfff" for c in value)
    if isinstance(value, dict):
        return any(_has_surrogates(k) or _has_surrogates(v) for k, v in value.items())
    return isinstance(value, list) and any(_has_surrogates(v) for v in value)


def load_glossary(folder: Path, root: Path, zipf: float = 3.0, timeout: float = 0.05) -> Glossary:
    yaml = YAML(typ="rt")
    terms: dict[str, Term] = {}
    problems: list[Problem] = []
    _load_word_cache(root)

    def rel(p: Path) -> str:
        return p.relative_to(root).as_posix() if p.is_relative_to(root) else str(p)

    if folder.is_dir():
        for path in sorted(p for suffix in ENTRY_FILES for p in folder.glob(f"*{suffix}")):
            term_id = path.stem
            if path.suffix == ".yml" and path.with_suffix(".yaml").exists():
                problems.append(Problem("G101", rel(path), 1, f"{path.stem}.yaml defines '{term_id}' too, so wutt "
                                        "ignores this file.", term_id))
                continue
            try:
                data = yaml.load(files.read(path))
            except Exception as e:
                line, problem = yaml_problem(e)
                problems.append(Problem("G101", rel(path), line, f"YAML error: {problem}", term_id))
                continue
            if not TERM_ID.match(term_id):
                problems.append(Problem("G101", rel(path), 1, f"'{term_id}' is not a valid term ID: use lower-case "
                                        "letters, digits, '_', '.' or '-'", term_id))
                continue
            if not isinstance(data, dict):
                problems.append(Problem("G101", rel(path), 1, "The entry is not a mapping.", term_id))
                continue
            lines = _key_lines(data)
            plain = files.plain(data)
            if _has_surrogates(plain):  # from YAML escapes such as "\ud800"; they can't be written out
                problems.append(Problem("G101", rel(path), 1, "The entry contains text that isn't valid Unicode.",
                                        term_id))
                continue
            try:
                entry = Entry.model_validate(plain)
            except ValidationError as e:
                for err in e.errors():
                    loc = [str(x) for x in err["loc"]]
                    key = ".".join(loc[:2]) if len(loc) > 1 and loc[1].isdigit() else (loc[0] if loc else "")
                    msg = err["msg"].removeprefix("Value error, ")
                    problems.append(Problem("G101", rel(path), lines.get(key, lines.get(loc[0] if loc else "", 1)),
                                            f"{'.'.join(loc) or 'entry'}: {msg}", term_id))
                continue
            terms[term_id] = Term(term_id, entry, path, rel(path), lines)
    glossary = Glossary(terms, problems, zipf, timeout)
    _save_word_cache(root)
    return glossary
