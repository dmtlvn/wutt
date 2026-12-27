"""Runs the rules: levels, ignore markers, fixes (ADR 0009 to 0011). Rules themselves know none of this."""

from __future__ import annotations

import difflib
import sys
import traceback
from collections import Counter, defaultdict
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from . import files
from .config import LEFT_OUT, CheckError, Settings
from .diagnostics import OFF, Diagnostic, plural, replace_spans
from .facts import Facts
from .parse import Marker
from .project import leads_out
from .rules import MarkerRule, Rule, RuleSet, original
from .text import normalise


@dataclass
class Result:
    diagnostics: list[Diagnostic]
    ignored: list[tuple[Diagnostic, Marker | None]] = field(default_factory=list)

    def statistics(self) -> list[tuple[str, str, int, int]]:
        shown = Counter(d.code for d in self.diagnostics)
        hidden = Counter(d.code for d, _ in self.ignored)
        names = {d.code: d.name for d in [*self.diagnostics, *(d for d, _ in self.ignored)]}
        return [(c, names[c], shown[c], hidden[c]) for c in sorted(names)]


def _names_rule(rules: RuleSet, selectors: list[str], d: Diagnostic) -> bool:
    return any(rules[d.code] in rules.resolve(s) for s in selectors)


def _marker_matches(rules: RuleSet, marker: Marker, d: Diagnostic) -> bool:
    if marker.selectors and not _names_rule(rules, marker.selectors, d):
        return False
    surface = normalise(d.surface or "").lower()
    return not marker.phrases or surface in {normalise(p).lower() for p in marker.phrases}


def run(facts: Facts, settings: Settings) -> Result:
    about_markers = [r for r in _enabled(facts, settings) if isinstance(r, MarkerRule)]
    # A marker may be there for a rule that `--select` leaves out, so that rule runs, too, before the marker is judged.
    judging = settings.without_select() if about_markers else settings
    found = [d for r in _enabled(facts, judging) if not isinstance(r, MarkerRule) for d in _reports(r, facts, judging)]
    reported, ignored, used = _apply_markers(found, facts, settings.rules)

    def asked_for(d: Diagnostic) -> bool:
        return settings.level(settings.rules[d.code], _doc_rel(facts, d.file)) != OFF
    unused = {m for pf in facts.pages.values() for m in pf.page.markers
              if m.directive != "ignore-end" and m not in used and _can_be_judged(m, judging, pf.doc_rel)}
    return Result(_fold([d for d in reported if asked_for(d)])
                  + [d for r in about_markers for d in _reports(r, facts, settings, unused)],
                  [(d, m) for d, m in ignored if asked_for(d)])


def _enabled(facts: Facts, settings: Settings) -> list[Rule]:
    doc_rels = list(facts.pages)
    return [cls(settings.options(cls)) for cls in settings.rules if settings.enabled_somewhere(cls, doc_rels)]


def _reports(rule: Rule, facts: Facts, settings: Settings, unused: set[Marker] | None = None) -> Iterator[Diagnostic]:
    """What a rule reports, with what only its settings and its metadata say, and without what is off.

    A rule that fails stops the check: without it, the result would look better than it is (ADR 0026).
    """
    try:
        for d in rule.check_markers(facts, unused or set()) if isinstance(rule, MarkerRule) else rule.check(facts):
            d.level = settings.level(type(rule), _doc_rel(facts, d.file))
            if d.level != OFF:
                d.name, d.fix = rule.name, rule.fix
                yield d
    except Exception as e:
        calls = traceback.extract_tb(e.__traceback__)
        module = sys.modules.get(type(rule).__module__)   # gone if another project's plugins have run since
        own = [c for c in calls if module and c.filename == module.__file__]
        at = own[-1] if own else calls[-1]
        path = original(Path(at.filename), settings.rules.originals)
        where = path.relative_to(facts.root).as_posix() if path.is_relative_to(facts.root) else str(path)
        raise CheckError(f"rule {rule.code} {rule.name} failed at {where}:{at.lineno}: {type(e).__name__}: {e}") from e


def _apply_markers(found: list[Diagnostic], facts: Facts, rules: RuleSet) -> tuple[
        list[Diagnostic], list[tuple[Diagnostic, Marker | None]], set[Marker]]:
    """What is still reported, what is ignored and by which marker, if it isn't by its page, and the markers used."""
    pages = {pf.rel: pf.page for pf in facts.pages.values()}
    ignored_lines = {rel: [(m, page.lines_ignored_by(m)) for m in page.markers] for rel, page in pages.items()}
    reported: list[Diagnostic] = []
    ignored: list[tuple[Diagnostic, Marker | None]] = []
    used: set[Marker] = set()
    for d in found:
        markers = [m for m, lines in ignored_lines.get(d.file, []) if d.line in lines and _marker_matches(rules, m, d)]
        used.update(markers)
        if markers or (d.file in pages and _names_rule(rules, pages[d.file].ignore, d)):
            ignored.append((d, markers[-1] if markers else None))
        else:
            reported.append(d)
    return reported, ignored, used


def _can_be_judged(m: Marker, settings: Settings, doc_rel: str) -> bool:
    """Whether a marker that silenced nothing is known to be needed by nobody.

    It isn't if every rule it names is off on its page, nor if it may be there for a rule that `--ignore` left out or
    that comes from a plugin which didn't run.
    """
    if settings.rules.missing:
        return False
    named = [settings.rules.resolve(s) for s in m.selectors]
    covered = [r for rs in named or [settings.rules] for r in rs if not issubclass(r, MarkerRule)]
    if any(settings.explain(r, doc_rel)[1] == LEFT_OUT for r in covered):
        return False
    return not all(named) or not covered or any(settings.level(r, doc_rel) != OFF for r in covered)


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
    """The place in the docs folder of a file that a diagnostic names, or None if it isn't there."""
    if rel in facts.doc_rels:
        return facts.doc_rels[rel]
    path = (facts.root / rel).resolve()
    return path.relative_to(facts.docs).as_posix() if path.is_relative_to(facts.docs) else None


# -- fixes -------------------------------------------------------------------------


def apply_fixes(facts: Facts, settings: Settings, result: Result, unsafe: bool, write: bool) -> tuple[int, str]:
    """Apply safe fixes (and unsafe ones if asked) of the reported diagnostics. Returns (count, diff)."""
    total, diff = 0, []
    for rel, group in sorted(_fixable(settings, result, unsafe).items()):
        path = facts.root / rel
        if leads_out(path, facts.root, facts.config):
            continue
        before = files.read(path)
        after, n = apply_edits(before, group)
        total += n
        diff += difflib.unified_diff(before.splitlines(True), after.splitlines(True), f"a/{rel}", f"b/{rel}")
        if write and n:
            files.write(path, after)
    return total, "".join(diff)


def left_alone(facts: Facts, settings: Settings, result: Result, unsafe: bool) -> list[str]:
    """The files that `apply_fixes` doesn't touch although it could fix something, because they are elsewhere."""
    return [rel for rel in sorted(_fixable(settings, result, unsafe))
            if leads_out(facts.root / rel, facts.root, facts.config)]


def _fixable(settings: Settings, result: Result, unsafe: bool) -> dict[str, list[Diagnostic]]:
    allowed = {"safe", "unsafe"} if unsafe else {"safe"}
    by_file: dict[str, list[Diagnostic]] = defaultdict(list)
    for d in result.diagnostics:
        if d.edits and d.fix in allowed and not settings.unfixable(settings.rules[d.code]):
            by_file[d.file].append(d)
    return by_file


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
    return replace_spans(source, [e for d in chosen for e in d.edits]), len(chosen)

