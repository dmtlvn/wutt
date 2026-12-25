"""The base class that every rule extends, and the set of rules that one run uses (ADR 0009 and 0028).

A rule is one module: metadata in the decorator, documentation and executable examples in the
docstring, an `Options` model, and a `check` function over the shared facts.
"""

from __future__ import annotations

import hashlib
import importlib
import importlib.util
import inspect
import pkgutil
import re
import sys
from collections.abc import Callable, Iterable, Iterator
from functools import cache, partial
from importlib.metadata import EntryPoint, entry_points
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar

from pydantic import BaseModel, ConfigDict

from ..diagnostics import Diagnostic, Edit

if TYPE_CHECKING:
    from ..facts import Facts, Mention, PageFacts
    from ..glossary import Term

_declared: list[type["Rule"]] = []   # every class with `@rule`, in the order in which Python ran them
CATEGORIES = {"G": "Glossary", "R": "References", "O": "Order", "H": "Highlighting", "V": "Vocabulary",
              "D": "Definitions", "I": "Ignore markers"}


def _kebab(name: str) -> str:
    return name.replace("_", "-")


def category(code: str) -> str:
    """The letters a rule code starts with."""
    return code.rstrip("0123456789")


class RuleOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", alias_generator=_kebab, populate_by_name=True, frozen=True)


def rule(code: str, name: str, default: str, fix: str | None = None, status: str = "stable",
         since: str | None = None):
    """Make a class a rule with this code and name. `since` is the first version of wutt that has the rule."""

    def declare(cls: type[Rule]) -> type[Rule]:
        if not re.fullmatch(r"[A-Z]+\d+", code):
            raise ValueError(f"rule code '{code}' must be letters followed by digits")
        cls.code, cls.name, cls.default, cls.fix, cls.status, cls.since = code, name, default, fix, status, since
        _declared.append(cls)
        return cls

    return declare


class Rule:
    code: ClassVar[str]
    name: ClassVar[str]
    default: ClassVar[str]
    fix: ClassVar[str | None]
    status: ClassVar[str]
    since: ClassVar[str | None]
    Options: ClassVar[type[RuleOptions]] = RuleOptions
    post: ClassVar[bool] = False   # runs after ignore markers are applied, so no marker can silence it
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

    def at_term(self, t: "Term", key: str, message: str, *, line: int | None = None, ways=(), details=()) -> Diagnostic:
        """A diagnostic at a key of a term entry, such as "summary"."""
        return Diagnostic(self.code, t.rel, line or t.line(key), 1, message, term=t.id, details=list(details),
                          ways=list(ways), context=t.id + key)

    def at_line(self, rel: str, line: int, message: str, *, col: int = 1, term=None, ways=(), details=(),
                edits=(), context: str = "") -> Diagnostic:
        """A diagnostic at a line of any file. `context` tells it apart from others on the page, whatever its line."""
        return Diagnostic(self.code, rel, line, col, message, term=term, details=list(details), ways=list(ways),
                          edits=list(edits), context=context or message)


def unwrap_edit(source: str, link) -> Edit | None:
    """Replace a link with its own text."""
    if min(link.src_start, link.src_end, link.text_start, link.text_end) < 0:
        return None
    return Edit(link.src_start, link.src_end, source[link.text_start:link.text_end])


class RuleSet:
    """The rules of one run, in the order the docs list them: by category, then by code.

    One process may check several projects, and each has only the built-in rules and its own.
    """

    def __init__(self, rules: Iterable[type[Rule]]):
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


@cache
def built_in() -> RuleSet:
    pkg = importlib.import_module(__name__)
    modules = [importlib.import_module(info.name) for info in pkgutil.walk_packages(pkg.__path__, __name__ + ".")]
    return RuleSet(r for m in modules for r in _named_in(m) if r.__module__ == m.__name__)


class NoSuchPackage(Exception):
    """The settings name a package that isn't installed, or that has no rules."""


def load(files: Iterable[Path] = (), packages: Iterable[str] = ()) -> RuleSet:
    """The built-in rules and those of a project, from its own files and from installed packages (ADR 0029)."""
    rules = [*built_in()]
    for path in files:
        rules += _plugin(path, path.stat().st_mtime_ns)
    for package in packages:
        entries = [e for e in entry_points(group="wutt.rules") if e.dist and _same(e.dist.name, package)]
        if not entries:
            raise NoSuchPackage(f"no installed package called '{package}' has rules for wutt. A file needs a path, "
                                "such as tools/rules.py.")
        for entry in entries:
            rules += _package(entry)
    return RuleSet(dict.fromkeys(rules))   # two plugins may bring the same rule


@cache
def _plugin(path: Path, changed: int) -> list[type[Rule]]:
    """The rules of a plugin file, which runs again only after a change.

    Python runs the modules that it imports only once, so a second run would miss the rules in those.
    """
    name = f"wutt_plugin_{path.stem}_{hashlib.sha1(str(path).encode()).hexdigest()[:8]}"   # two may share a stem
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise ImportError(f"can't load plugin {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module   # Python and pydantic look there for a class's source and for the types it names
    try:
        return _declared_by(partial(spec.loader.exec_module, module)) + _named_in(module)
    except BaseException:
        del sys.modules[name]
        raise


def _same(a: str, b: str) -> bool:
    """Whether two spellings name the same package: pip takes `My_Rules` for `my-rules`."""
    return re.sub(r"[-_.]+", "-", a).lower() == re.sub(r"[-_.]+", "-", b).lower()


@cache
def _package(entry: EntryPoint) -> list[type[Rule]]:
    return _declared_by(entry.load) + _named_in(entry.load())


def _declared_by(run: Callable[[], object]) -> list[type[Rule]]:
    """The rules that some code declares while it runs, also in the modules it imports."""
    start = len(_declared)
    run()
    return _declared[start:]


def _named_in(module: object) -> list[type[Rule]]:
    """The rules that a module declares or imports by name."""
    return [v for v in vars(module).values() if isinstance(v, type) and issubclass(v, Rule) and "code" in vars(v)]


def wrap_edit(m) -> Edit | None:
    """Turn a plain mention into a term link, in the syntax of the text around it."""
    s, e = m.block.source_span(m.start, m.end)
    if s < 0 or m.in_other_link or m.in_heading:
        return None
    source = m.page.page.source
    if m.block.code[m.start]:
        span = _code_span(m, source, s, e)
        if span is None:
            return None
        s, e = span
    src = source[s:e]
    if m.block.html:
        return Edit(s, e, f'<a href="term:{m.term}">{src}</a>')
    return Edit(s, e, f"[{src}](term:{m.term})")


def _code_span(m, source: str, s: int, e: int) -> tuple[int, int] | None:
    """A link can't go inside inline code, so it wraps the whole code span, if the mention is all of it."""
    if m.block.html:
        open_ = source.rfind("<", 0, s)
        close = re.match(r"</code\s*>", source[e:], re.IGNORECASE)
        if open_ < 0 or not close or not re.fullmatch(r"<code\b[^>]*>", source[open_:s], re.IGNORECASE):
            return None
        return open_, e + close.end()
    ticks = re.search(r"(`+) ?$", source[:s])
    close = re.match(rf" ?{ticks.group(1)}(?!`)", source[e:]) if ticks else None
    return (ticks.start(), e + close.end()) if ticks and close else None


def scope_key(m, scope: str) -> tuple:
    return (m.page.rel,) if scope == "page" else (m.page.rel, m.section)
