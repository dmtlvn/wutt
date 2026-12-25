"""Runs the rules: levels, ignore markers, fixes (ADR 0009 to 0011). Rules themselves know none of this."""

from __future__ import annotations

import difflib
import traceback
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from . import files
from . import rules as registry
from .config import CheckError, Settings
from .diagnostics import OFF, Diagnostic, plural
from .facts import Facts, PageFacts
from .glossary import normalise
from .parse import Marker


@dataclass
class Result:
    diagnostics: list[Diagnostic]
    ignored: list[tuple[Diagnostic, Marker | None]] = field(default_factory=list)

    def statistics(self) -> list[tuple[str, str, int, int]]:
        shown = Counter(d.code for d in self.diagnostics)
        hidden = Counter(d.code for d, _ in self.ignored)
        codes = sorted(set(shown) | set(hidden))
        return [(c, registry.REGISTRY[c].name, shown[c], hidden[c]) for c in codes]


def _marker_matches(marker_selectors: list[str], phrases: list[str], d: Diagnostic) -> bool:
    rule = registry.REGISTRY.get(d.code)
    if marker_selectors and not any(rule in registry.resolve(s) for s in marker_selectors):
        return False
    if phrases:
        surface = normalise(d.surface or "").lower()
        return surface in {normalise(p).lower() for p in phrases}
    return True


def _scopes(pf: PageFacts) -> list[tuple[Marker, int, int]]:
    """The line range each ignore marker covers."""
    out = []
    markers = pf.page.markers
    for i, m in enumerate(markers):
        if m.directive == "ignore":
            if m.block is not None:
                out.append((m, m.block.line, m.block.end_line))
            else:
                lo, hi = m.next_lines or (0, -1)
                out.append((m, lo, hi))
        elif m.directive == "ignore-start":
            end = next((e.line for e in markers[i + 1:] if e.directive == "ignore-end"), 10 ** 9)
            out.append((m, m.line, end))
    return out


def _diagnostics(rule: registry.Rule, facts: Facts) -> Iterator[Diagnostic]:
    """What a rule reports. A rule that fails stops the check: without it, the result would look better than it is."""
    try:
        yield from rule.check(facts)
    except Exception as e:
        calls = traceback.extract_tb(e.__traceback__)
        own = [c for c in calls if c.filename == type(rule).check.__code__.co_filename]
        at = own[-1] if own else calls[-1]
        path = Path(at.filename)
        where = path.relative_to(facts.root).as_posix() if path.is_relative_to(facts.root) else str(path)
        raise CheckError(f"rule {rule.code} {rule.name} failed at {where}:{at.lineno}: {type(e).__name__}: {e}") from e


def run(facts: Facts, settings: Settings) -> Result:
    doc_rels = list(facts.pages)
    by_rel = {pf.rel: pf for pf in facts.pages.values()}
    active = [cls for cls in registry.REGISTRY.values() if settings.enabled_somewhere(cls, doc_rels)]
    instances = [cls(settings.options(cls)) for cls in active]

    def level_of(cls, d: Diagnostic) -> str:
        pf = by_rel.get(d.file)
        return settings.level(cls, pf.doc_rel if pf else _doc_rel(facts, d.file))

    kept: list[Diagnostic] = []
    for r in (i for i in instances if not i.post):
        for d in _diagnostics(r, facts):
            d.level = level_of(type(r), d)
            if d.level == OFF:
                continue
            d.name, d.fix = r.name, r.fix
            kept.append(d)

    ignored: list[tuple[Diagnostic, Marker | None]] = []
    usage: dict[int, int] = defaultdict(int)
    scopes = {rel: _scopes(pf) for rel, pf in by_rel.items()}
    out: list[Diagnostic] = []
    for d in kept:
        pf = by_rel.get(d.file)
        hit: Marker | None = None
        silenced = False
        if pf is not None:
            if pf.page.ignore and any(registry.REGISTRY[d.code] in registry.resolve(s) for s in pf.page.ignore):
                silenced = True
            for m, lo, hi in scopes[d.file]:
                if lo <= d.line <= hi and _marker_matches(m.selectors, m.phrases, d):
                    usage[id(m)] += 1
                    hit, silenced = m, True
        if silenced:
            ignored.append((d, hit))
        else:
            out.append(d)
    facts.marker_usage = dict(usage)
    facts.inert_markers = {id(m) for pf in facts.pages.values() for m in pf.page.markers
                           if _inert(m, settings, pf.doc_rel)}
    out = _fold(out)

    for r in (i for i in instances if i.post):
        for d in _diagnostics(r, facts):
            d.level = level_of(type(r), d)
            if d.level != OFF:
                d.name, d.fix = r.name, r.fix
                out.append(d)
    return Result(out, ignored)


def _inert(m: Marker, settings: Settings, doc_rel: str) -> bool:
    """Whether every rule a marker names is off on its page, so that it can't have been needed."""
    named = [registry.resolve(s) for s in m.selectors]
    return bool(named) and all(named) and all(settings.level(r, doc_rel) == OFF for rs in named for r in rs)


def _fold(diags: list[Diagnostic]) -> list[Diagnostic]:
    """Keep the first diagnostic of each group on a page, and count the others in it."""
    first: dict[tuple, Diagnostic] = {}
    count: Counter = Counter()
    out = []
    for d in sorted(diags, key=lambda d: d.sort_key):
        if d.group is None:
            out.append(d)
            continue
        key = (d.code, d.file, d.group)
        if key in first:
            count[key] += 1
        else:
            first[key] = d
            out.append(d)
    for key, n in count.items():
        d = first[key]
        d.details.insert(1 if d.details else 0, f"{plural(n, 'more ' + d.more)} on this page.")
    return out


def _doc_rel(facts: Facts, rel: str) -> str | None:
    path = (facts.root / rel).resolve()
    docs = (facts.root / facts.config.docs).resolve()
    return path.relative_to(docs).as_posix() if path.is_relative_to(docs) else None


# -- fixes -------------------------------------------------------------------------


def apply_fixes(facts: Facts, settings: Settings, result: Result, unsafe: bool, write: bool) -> tuple[int, str]:
    """Apply safe fixes (and unsafe ones if asked) of the reported diagnostics. Returns (count, diff)."""
    allowed = {"safe", "unsafe"} if unsafe else {"safe"}
    by_file: dict[str, list[Diagnostic]] = defaultdict(list)
    for d in result.diagnostics:
        rule = registry.REGISTRY[d.code]
        if d.edits and d.fix in allowed and not settings.unfixable(rule):
            by_file[d.file].append(d)
    total, diff = 0, []
    for rel, group in sorted(by_file.items()):
        path = facts.root / rel
        before = files.read(path)
        after, n = apply_edits(before, group)
        total += n
        diff += difflib.unified_diff(before.splitlines(True), after.splitlines(True), f"a/{rel}", f"b/{rel}")
        if write and n:
            files.write(path, after)
    return total, "".join(diff)


def apply_edits(source: str, diags: list[Diagnostic]) -> tuple[str, int]:
    """Apply each diagnostic's edits atomically, skipping any that overlap edits already applied."""
    taken: list[tuple[int, int]] = []
    chosen: list[Diagnostic] = []
    for d in sorted(diags, key=lambda d: min(e.start for e in d.edits)):
        spans = [(e.start, e.end) for e in d.edits]
        if any(s < 0 or e > len(source) or s > e for s, e in spans):
            continue
        if any((s < te and ts < e) or (s == e == ts) for s, e in spans for ts, te in taken):
            continue
        taken += spans
        chosen.append(d)
    edits = sorted((e for d in chosen for e in d.edits), key=lambda e: (e.start, e.end), reverse=True)
    for e in edits:
        source = source[:e.start] + e.replacement + source[e.end:]
    return source, len(chosen)

