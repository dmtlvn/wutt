"""The glossary: one entry per term, read from YAML files (ADR 0003)."""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from .forms import ALL_PATTERNS, SHORT_TEXT_TIMEOUT, CompiledForm, FormSpec, Matcher, compile_form, text_view
from .text import normalise
from .time_limit import TimeLimit
from .words import load_word_cache, save_word_cache, variants
from .yaml_files import YamlError
from .yaml_files import load as load_yaml

ENTRY_FILES = (".yaml", ".yml")
TERM_ID = re.compile(r"[a-z0-9][a-z0-9_.-]*")   # all of it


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
        if isinstance(v, str) and not TERM_ID.fullmatch(v):
            raise ValueError(f"'{v}' is not a term ID")
        return v


@dataclass(eq=False)
class Term:
    id: str
    entry: Entry
    path: Path
    rel: str
    key_lines: dict[str, int]
    forms: list[CompiledForm] = field(default_factory=list)
    rejects: list[CompiledForm] = field(default_factory=list)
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
            self._own = Matcher(self.forms, SHORT_TEXT_TIMEOUT)
        return bool(self._own.find(text_view(normalise(text)), detected_only=False))

    def canonical(self, plural: bool = False) -> str:
        if plural:
            v = variants(self.name, True)
            if len(v) > 1:
                return v[1][0]
        return self.name


def by_name(terms: Iterable[Term]) -> list[Term]:
    return sorted(terms, key=lambda t: t.name.lower())


@dataclass
class Problem:
    """An entry that wutt can't read, or a part of one. G101 reports it."""

    rel: str
    line: int
    message: str
    term: str | None = None


class Glossary:
    def __init__(self, terms: dict[str, Term], problems: list[Problem], regex_timeout: float):
        self.terms = terms
        self.problems = problems
        self.forms = Matcher([f for t in terms.values() for f in t.forms], regex_timeout)
        self.rejects = Matcher([f for t in terms.values() for f in t.rejects], regex_timeout)


def load_glossary(folder: Path, root: Path, common_word_zipf: float = 3.0, regex_timeout: float = 0.05) -> Glossary:
    terms: dict[str, Term] = {}
    problems: list[Problem] = []
    time = TimeLimit(ALL_PATTERNS)
    load_word_cache(root)
    for path in sorted(p for suffix in ENTRY_FILES for p in folder.glob(f"*{suffix}")):
        rel = path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)
        term = _read_entry(path, rel)
        if isinstance(term, Term):
            _compile_forms(term, common_word_zipf, time)
            terms[term.id] = term
        else:
            problems += term
    glossary = Glossary(terms, problems, regex_timeout)
    save_word_cache(root)   # now, because building the matchers looks up the plurals
    return glossary


def _read_entry(path: Path, rel: str) -> Term | list[Problem]:
    """The term that a file registers, or why it registers none."""
    term_id = path.stem

    def invalid(message: str, line: int = 1) -> list[Problem]:
        return [Problem(rel, line, message, term_id)]

    if path.suffix == ".yml" and path.with_suffix(".yaml").exists():
        return invalid(f"{term_id}.yaml defines '{term_id}' too, so wutt ignores this file.")
    try:
        data, lines = load_yaml(path)
    except YamlError as e:
        return invalid(f"YAML error: {e.problem}", e.line)
    if not TERM_ID.fullmatch(term_id):
        return invalid(f"'{term_id}' is not a valid term ID: use lower-case letters, digits, '_', '.' or '-'")
    if not isinstance(data, dict):
        return invalid("The entry is not a mapping.")
    if _has_surrogates(data):  # from YAML escapes such as "\ud800"; they can't be written out
        return invalid("The entry contains text that isn't valid Unicode.")
    try:
        return Term(term_id, Entry.model_validate(data), path, rel, lines)
    except ValidationError as e:
        return [p for err in e.errors() for p in invalid(*_explain(err["loc"], err["msg"], lines))]


def _explain(loc: tuple[int | str, ...], message: str, lines: dict[str, int]) -> tuple[str, int]:
    """What is wrong with a field of an entry, and in which line."""
    names = [str(x) for x in loc]
    field_name = names[0] if names else ""
    item = ".".join(names[:2]) if len(names) > 1 and names[1].isdigit() else field_name
    line = lines.get(item, lines.get(field_name, 1))
    return f"{'.'.join(names) or 'entry'}: {message.removeprefix('Value error, ')}", line


def _compile_forms(t: Term, common_word_zipf: float, time: TimeLimit) -> None:
    """Give a term its forms, of which its name is always the first."""
    def compiled(key: str, specs: list[FormSpec]) -> list[CompiledForm]:
        return [compile_form(t.id, spec, i, key == "reject", t.key_lines.get(f"{key}.{i}", t.line(key)),
                             common_word_zipf, time) for i, spec in enumerate(specs)]

    name = FormSpec.model_validate({"text": t.entry.name})
    t.forms = [compile_form(t.id, name, -1, False, t.line("name"), common_word_zipf), *compiled("forms", t.entry.forms)]
    t.rejects = compiled("reject", t.entry.reject)


def _has_surrogates(value) -> bool:
    if isinstance(value, str):
        return any("\ud800" <= c <= "\udfff" for c in value)
    if isinstance(value, dict):
        return any(_has_surrogates(k) or _has_surrogates(v) for k, v in value.items())
    return isinstance(value, list) and any(_has_surrogates(v) for v in value)
