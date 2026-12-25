"""The rule registry and the base class that every rule extends (ADR 0009).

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
from collections.abc import Iterator
from importlib.metadata import entry_points
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar

from pydantic import BaseModel, ConfigDict

from ..diagnostics import Diagnostic, Edit

if TYPE_CHECKING:
    from ..facts import Facts, Mention, PageFacts
    from ..glossary import Term

REGISTRY: dict[str, type["Rule"]] = {}
BY_NAME: dict[str, type["Rule"]] = {}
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
    """Register a rule class under its code and name. `since` is the first version of wutt that has the rule."""

    def register(cls: type[Rule]) -> type[Rule]:
        if not re.fullmatch(r"[A-Z]+\d+", code):
            raise ValueError(f"rule code '{code}' must be letters followed by digits")
        for table, key in ((REGISTRY, code), (BY_NAME, name)):
            # A plugin is loaded again for each project and after each fix, but it can't take a built-in rule's place.
            other = table.get(key)
            if other and (other.__qualname__ != cls.__qualname__ or
                          (other.__module__ != cls.__module__ and other.__module__.startswith(f"{__name__}."))):
                raise ValueError(f"rule '{key}' is registered twice")
        cls.code, cls.name, cls.default, cls.fix, cls.status, cls.since = code, name, default, fix, status, since
        REGISTRY[code] = cls
        BY_NAME[name] = cls
        return cls

    return register


class Rule:
    code: ClassVar[str]
    name: ClassVar[str]
    default: ClassVar[str]
    fix: ClassVar[str | None]
    status: ClassVar[str]
    since: ClassVar[str | None]
    Options: ClassVar[type[RuleOptions]] = RuleOptions
    post: ClassVar[bool] = False   # runs after ignore markers are applied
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
        line, col = m.pos
        return Diagnostic(self.code, m.page.rel, line, col, message, term=m.term, surface=m.surface,
                          details=list(details), ways=list(ways), edits=list(edits), context=m.block.text)

    def at_text(self, pf: "PageFacts", block, start: int, end: int, message: str, *, term=None,
                ways=(), edits=(), details=()) -> Diagnostic:
        offset = next((o for o in block.offsets[start:end] if o >= 0), -1)
        line, col = pf.page.position(offset) if offset >= 0 else (block.line, 1)
        return Diagnostic(self.code, pf.rel, line, col, message, term=term, surface=block.text[start:end],
                          details=list(details), ways=list(ways), edits=list(edits), context=block.text)

    def at_term(self, t: "Term", key: str, message: str, *, line: int | None = None, ways=(), details=()) -> Diagnostic:
        return Diagnostic(self.code, t.rel, line or t.line(key), 1, message, term=t.id, details=list(details),
                          ways=list(ways), context=t.id + key)

    def at_line(self, rel: str, line: int, message: str, *, col: int = 1, term=None, ways=(), details=(),
                edits=(), context: str = "") -> Diagnostic:
        return Diagnostic(self.code, rel, line, col, message, term=term, details=list(details), ways=list(ways),
                          edits=list(edits), context=context or message)


def unwrap_edit(source: str, link) -> Edit | None:
    """Replace a link with its own text."""
    if min(link.src_start, link.src_end, link.text_start, link.text_end) < 0:
        return None
    return Edit(link.src_start, link.src_end, source[link.text_start:link.text_end])


def load_builtin() -> None:
    pkg = importlib.import_module(__name__)
    for info in pkgutil.walk_packages(pkg.__path__, __name__ + "."):
        importlib.import_module(info.name)


def load_plugins(paths: list[Path]) -> None:
    for path in paths:
        name = f"wutt_plugin_{path.stem}_{hashlib.sha1(str(path).encode()).hexdigest()[:8]}"   # two may share a stem
        spec = importlib.util.spec_from_file_location(name, path)
        if spec is None or spec.loader is None:
            raise ImportError(f"can't load plugin {path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module   # Python and pydantic look there for a class's source and for the types it names
        spec.loader.exec_module(module)
    for ep in entry_points(group="wutt.rules"):
        ep.load()


def catalogue() -> list[type[Rule]]:
    """Every rule in the order the docs list them: by category, then by code."""
    order = list(CATEGORIES)

    def key(cls: type[Rule]) -> tuple[int, str]:
        cat = cls.category()
        return (order.index(cat) if cat in order else len(order), cls.code)
    return sorted(REGISTRY.values(), key=key)


def resolve(selector: str) -> list[type[Rule]]:
    """The rules a selector names: `all`, a category prefix, a code or a name."""
    if selector == "all":
        return list(REGISTRY.values())
    if selector in REGISTRY:
        return [REGISTRY[selector]]
    if selector in BY_NAME:
        return [BY_NAME[selector]]
    return [r for r in REGISTRY.values() if r.category() == selector]


def specificity(selector: str) -> int:
    if selector == "all":
        return 0
    if selector in REGISTRY or selector in BY_NAME:
        return 2
    return 1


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
