"""The base classes that rules extend, and the set of rules that one run uses (ADR 0009, 0028 and 0033).

A rule is one module: metadata in the decorator, documentation and executable examples in the
docstring, an `Options` model, and a `check` function over the shared facts.
"""

from __future__ import annotations

import importlib
import inspect
import pkgutil
import re
from collections import defaultdict
from collections.abc import Iterable, Iterator, Mapping
from functools import cache
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar, Literal

from pydantic import BaseModel, ConfigDict

from ..diagnostics import Diagnostic, FixKind, Level

if TYPE_CHECKING:
    from ..facts import Facts, LinkSite, Mention, PageFacts
    from ..glossary import Term
    from ..parse import Marker

Scope = Literal["page", "section"]
Status = Literal["stable", "preview"]
declared: list[type["Rule"]] = []   # every class with `@rule`, in the order in which Python ran them
CATEGORIES = {"G": "Glossary", "R": "References", "O": "Order", "H": "Highlighting", "V": "Vocabulary",
              "D": "Definitions", "I": "Ignore markers"}


def _kebab(name: str) -> str:
    return name.replace("_", "-")


def category(code: str) -> str:
    """The letters a rule code starts with."""
    return code.rstrip("0123456789")


class RuleOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", alias_generator=_kebab, populate_by_name=True, frozen=True)


def rule(code: str, name: str, default: Level, fix: FixKind | None = None, status: Status = "stable",
         since: str | None = None):
    """Make a class a rule with this code and name. `since` is the first version of wutt that has the rule."""

    def declare(cls: type[Rule]) -> type[Rule]:
        if not re.fullmatch(r"[A-Z]+\d+", code):
            raise ValueError(f"rule code '{code}' must be letters followed by digits")
        cls.code, cls.name, cls.default, cls.fix, cls.status, cls.since = code, name, default, fix, status, since
        declared.append(cls)
        return cls

    return declare


class Rule:
    code: ClassVar[str]
    name: ClassVar[str]
    default: ClassVar[Level]
    fix: ClassVar[FixKind | None]
    status: ClassVar[Status]
    since: ClassVar[str | None]
    Options: ClassVar[type[RuleOptions]] = RuleOptions
    opts: Any                      # an instance of the rule's own `Options`

    def __init__(self, options: RuleOptions | None = None):
        self.opts = options if options is not None else self.Options()

    @classmethod
    def category(cls) -> str:
        return category(cls.code)

    @classmethod
    def doc(cls) -> str:
        return inspect.cleandoc(cls.__doc__ or "")

    @classmethod
    def summary(cls) -> str:
        doc = cls.doc()
        return doc.splitlines()[0] if doc else ""

    def check(self, facts: "Facts") -> Iterator[Diagnostic]:
        raise NotImplementedError

    # -- helpers for building diagnostics -------------------------------------------

    def at(self, m: "Mention", message: str, *, ways=(), edits=(), details=()) -> Diagnostic:
        """A diagnostic at a mention."""
        line, col = m.pos
        return Diagnostic(self.code, m.page.rel, line, col, message, term=m.term, surface=m.surface,
                          details=list(details), ways=list(ways), edits=list(edits), context=m.block.text)

    def at_text(self, pf: "PageFacts", block, start: int, end: int, message: str, *, term=None,
                ways=(), edits=(), details=()) -> Diagnostic:
        """A diagnostic at some characters of a block of text."""
        offset = next((o for o in block.offsets[start:end] if o >= 0), -1)
        line, col = pf.page.position(offset) if offset >= 0 else (block.line, 1)
        return Diagnostic(self.code, pf.rel, line, col, message, term=term, surface=block.text[start:end],
                          details=list(details), ways=list(ways), edits=list(edits), context=block.text)

    def at_link(self, pf: PageFacts, site: LinkSite, message: str, *, term=None, ways=()) -> Diagnostic:
        """A diagnostic at the text of a link."""
        return self.at_text(pf, site.block, site.link.start, site.link.end, message, term=term, ways=ways)

    def at_term(self, t: "Term", key: str, message: str, *, line: int | None = None, ways=(), details=()) -> Diagnostic:
        """A diagnostic at a key of a term entry, such as "summary"."""
        return Diagnostic(self.code, t.rel, line or t.line(key), 1, message, term=t.id, details=list(details),
                          ways=list(ways), context=t.id + key)

    def at_line(self, rel: str, line: int, message: str, *, col: int = 1, term=None, ways=(), details=(),
                edits=(), context: str = "") -> Diagnostic:
        """A diagnostic at a line of any file. `context` tells it apart from others on the page, whatever its line."""
        return Diagnostic(self.code, rel, line, col, message, term=term, details=list(details), ways=list(ways),
                          edits=list(edits), context=context or message)


class MarkerRule(Rule):
    """A rule about ignore markers. It runs after the other rules, and no marker can silence it."""

    def check(self, facts: Facts) -> Iterator[Diagnostic]:
        raise TypeError("the engine calls check_markers instead")

    def check_markers(self, facts: Facts, unused: set[Marker]) -> Iterator[Diagnostic]:
        """`unused` has the markers that silenced nothing, although at least one of their rules was on."""
        raise NotImplementedError


class RuleSet:
    """The rules of one run, in the order the docs list them: by category, then by code.

    One process may check several projects, and each has only the built-in rules and its own.
    """

    def __init__(self, rules: Iterable[type[Rule]], originals: Mapping[Path, Path] | None = None,
                 missing: Iterable[str] = ()):
        self.originals = originals or {}   # where the plugins are in the project, by their registered copy
        self.missing = tuple(missing)      # why plugins were left out, so that a code of theirs is no mistake
        self._by_code: dict[str, type[Rule]] = {}
        self._by_name: dict[str, type[Rule]] = {}
        order = list(CATEGORIES)
        for r in sorted(rules, key=lambda r: (order.index(c) if (c := r.category()) in order else len(order), r.code)):
            for table, key in ((self._by_code, r.code), (self._by_name, r.name)):
                if table.setdefault(key, r) is not r:
                    raise ValueError(f"rule '{key}' is registered twice")

    def __iter__(self) -> Iterator[type[Rule]]:
        return iter(self._by_code.values())

    def __getitem__(self, code: str) -> type[Rule]:
        return self._by_code[code]

    def find(self, key: str) -> type[Rule] | None:
        """The rule with this code, in any case, or this name."""
        return self._by_code.get(key.upper()) or self._by_name.get(key)

    def resolve(self, selector: str) -> list[type[Rule]]:
        """The rules a selector names: `all`, a category prefix, a code or a name."""
        if selector == "all":
            return list(self)
        if one := self._by_code.get(selector) or self._by_name.get(selector):
            return [one]
        return [r for r in self if r.category() == selector]

    def specificity(self, selector: str) -> int:
        if selector == "all":
            return 0
        return 2 if selector in self._by_code or selector in self._by_name else 1

    def selectors(self) -> list[str]:
        """Everything that `resolve` knows."""
        return sorted({*self._by_code, *self._by_name, *(r.category() for r in self), "all"})


def original(path: Path, originals: Mapping[Path, Path]) -> Path:
    """The file in the project that a file of a registered plugin is a copy of. Any other file stays as it is."""
    found = (there / path.relative_to(copy) for copy, there in originals.items() if path.is_relative_to(copy))
    return next(found, path)


@cache
def built_in() -> RuleSet:
    pkg = importlib.import_module(__name__)
    modules = [importlib.import_module(info.name) for info in pkgutil.walk_packages(pkg.__path__, __name__ + ".")]
    return RuleSet(r for m in modules for r in named_in(m) if r.__module__ == m.__name__)


def named_in(module: object) -> list[type[Rule]]:
    """The rules that a module declares or imports by name."""
    return [v for v in vars(module).values() if isinstance(v, type) and issubclass(v, Rule) and "code" in vars(v)]


def by_scope(mentions: Iterable[Mention], scope: Scope, per_term: bool = True) -> list[list[Mention]]:
    """The mentions of each page or section, or those of each term there, in the order of the text."""
    groups: dict[tuple, list[Mention]] = defaultdict(list)
    for m in mentions:
        place = (m.page.rel, m.section if scope == "section" else None)
        groups[(*place, m.term) if per_term else place].append(m)
    return list(groups.values())
