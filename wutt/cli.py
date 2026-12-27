"""Command-line interface."""

from __future__ import annotations

import contextlib
import difflib
import io
import json
import sys
import traceback
from collections.abc import Callable
from functools import cache
from pathlib import Path
from typing import Annotated, NoReturn, Optional

import typer
from pydantic import ValidationError

from . import __version__, files, hooks, install, registry, ruledocs, schema, skill, term_edits
from .agents import AGENTS, Agent
from .config import CONFIG_NAME, CheckError, ConfigError, Settings, find_config
from .diagnostics import ERROR, FORMATTERS, JSON_VERSION, plural
from .engine import Result, apply_fixes, left_alone, run
from .facts import Facts
from .glossary import TERM_ID, by_name
from .project import OUTSIDE, LeadsOut, leads_out, load, load_rules, locate, make_sure_it_stays
from .render import from_elsewhere, render, unsafe_target
from .rules import RuleSet, built_in
from .text import LONGEST, one_line

app = typer.Typer(add_completion=False, no_args_is_help=True,
                  help="wutt: lint documentation against its glossary.")
term_app = typer.Typer(no_args_is_help=True, help="Inspect and change glossary terms.")
config_app = typer.Typer(no_args_is_help=True, help="Inspect the configuration.")
skill_app = typer.Typer(no_args_is_help=True, help="The agent skill: how to write docs that wutt checks.")
plugin_app = typer.Typer(no_args_is_help=True, help="Register the plugins that wutt may run on this computer.")
app.add_typer(term_app, name="term")
app.add_typer(config_app, name="config")
app.add_typer(plugin_app, name="plugin")
app.add_typer(skill_app, name="skill")

FIX_ROUNDS = 10
ConfigOpt = Annotated[Optional[Path], typer.Option("--config", "-c", help=f"Path to {CONFIG_NAME}.")]


def _say(line: str, limit: int | None = None, err: bool = False) -> None:
    """Print a line that quotes the docs or the settings. Whatever they say, it stays one line."""
    typer.echo(one_line(line, limit), err=err)


def _fail(msg: str) -> NoReturn:
    _say(f"wutt: {msg}", err=True)
    raise typer.Exit(2)


@contextlib.contextmanager
def _writing(path: Path):
    """Stop with a message if a file that the user named can't be written."""
    try:
        yield
    except OSError as e:
        _fail(f"can't write '{path.as_posix()}': {e.strerror}")


def _one_of(option: str, value: str, choices: tuple[str, ...]) -> None:
    if value not in choices:
        _fail(f"{option}: '{value}' is not one of {', '.join(choices)}")


def _version(value: bool) -> None:
    if value:
        typer.echo(f"wutt {__version__}")
        raise typer.Exit


@app.callback()
def _main(version: Annotated[bool, typer.Option("--version", callback=_version, is_eager=True,
                                                help="Show the version and exit.")] = False) -> None:
    pass


def _load(config: Path | None, own_rules: bool = False) -> Facts:
    """Read the project. Without `own_rules`, its plugins aren't needed, so they don't run."""
    try:
        return load(config, use=None if own_rules else built_in())
    except ConfigError as e:
        _fail(str(e))


def _split(values: list[str] | None) -> list[str]:
    return [x.strip() for v in values or [] for x in v.split(",") if x.strip()]


def _settings(facts: Facts, select=None, extend_select=None, ignore=None) -> Settings:
    try:
        return Settings.from_facts(facts, _split(select), _split(extend_select), _split(ignore))
    except ConfigError as e:
        _fail(str(e))


def _run(facts: Facts, settings: Settings) -> Result:
    try:
        return run(facts, settings)
    except CheckError as e:
        _fail(str(e))


def _keep(facts: Facts, paths: list[Path] | None) -> Callable[[str], bool]:
    """A test for what to report: everything, or only what is in these files and folders.

    A path may have none of the files that wutt reads. That must not look as if they were fine, so wutt says so, and
    stops if no path has any. It goes on if one has, because a shell makes a list with everything from `docs/*`.
    """
    if not paths:
        return lambda rel: True

    @cache
    def places(rel: str) -> set[Path]:   # the docs or the glossary may be outside the project folder
        path = files.place_of(facts.root / rel)
        return {path, path.resolve(), *path.parents}

    named: set[Path] = set()
    skipped = []
    for p in paths:
        if not p.exists():
            _fail(f"there is no file or folder '{p.as_posix()}'")
        either = {files.place_of(p), p.resolve()}   # somebody may name a symlink or its target
        if any(places(rel) & either for rel in facts.files_read()):
            named |= either
        else:
            skipped.append(p)
    for p in skipped:
        why = ("has none of this project's pages or term entries in it" if p.is_dir()
               else "isn't one of this project's pages or term entries")
        _say(f"wutt: '{p.as_posix()}' {why}, so wutt skipped it.", err=True)
    if not named:
        _fail("there is nothing left to look at. In wutt.yaml, `docs`, `include` and `exclude` say which files are "
              "pages.")
    return lambda rel: bool(places(rel) & named)


def _only(result: Result, keep) -> Result:
    return Result([d for d in result.diagnostics if keep(d.file)], [(d, m) for d, m in result.ignored if keep(d.file)])


def _say_what_is_left(rels: list[str]) -> None:
    for rel in rels:
        _say(f"wutt: {rel} {OUTSIDE}, so wutt left it alone.", err=True)


def _doc_rel(facts: Facts, path: Path) -> str | None:
    p = files.place_of(path)
    if not p.exists():
        p = files.place_of(facts.docs / path)
    return p.relative_to(facts.docs).as_posix() if p.is_relative_to(facts.docs) else None


# -- check -------------------------------------------------------------------------


@app.command()
def check(paths: Annotated[Optional[list[Path]], typer.Argument(help="Only report on these files or folders.")] = None,
          fix: Annotated[bool, typer.Option("--fix", help="Apply safe fixes.")] = False,
          unsafe_fixes: Annotated[bool, typer.Option("--unsafe-fixes", help="With --fix or --diff, also apply "
                                                     "unsafe fixes.")] = False,
          diff: Annotated[bool, typer.Option("--diff", help="Show the fixes as a diff instead of applying "
                                             "them.")] = False,
          select: Annotated[Optional[list[str]], typer.Option(help="Run only these rules (codes, names, "
                                                                   "categories).")] = None,
          extend_select: Annotated[Optional[list[str]], typer.Option(help="Also run these rules.")] = None,
          ignore: Annotated[Optional[list[str]], typer.Option(help="Don't run these rules.")] = None,
          output_format: Annotated[str, typer.Option("--output-format", "-f",
                                                     help="text, agent, json or github")] = "text",
          statistics: Annotated[bool, typer.Option("--statistics", help="Count diagnostics and ignored diagnostics "
                                                   "per rule.")] = False,
          exit_zero: Annotated[bool, typer.Option("--exit-zero", help="Exit with 0 even if there are errors.")] = False,
          config: ConfigOpt = None):
    """Lint the docs against the glossary."""
    _one_of("--output-format", output_format, tuple(FORMATTERS))
    facts = _load(config, own_rules=True)
    settings = _settings(facts, select, extend_select, ignore)
    for problem in settings.not_run():   # a check that skipped a rule must not look like one that passed it
        _say(f"wutt: {problem}", err=True)
    keep = _keep(facts, paths)
    result = _only(_run(facts, settings), keep)
    if diff:
        n, text = apply_fixes(facts, settings, result, unsafe=unsafe_fixes, write=False)
        typer.echo(text, nl=False)
        typer.echo(f"Would fix {plural(n, 'problem')}.", err=True)
        _say_what_is_left(left_alone(facts, settings, result, unsafe_fixes))
        raise typer.Exit(1 if n else 0)
    if fix:
        total = 0
        for _ in range(FIX_ROUNDS):  # one fix can make another possible, so repeat until nothing is left
            n, _ = apply_fixes(facts, settings, result, unsafe=unsafe_fixes, write=True)
            if not n:
                break
            total += n
            facts = _load(config, own_rules=True)
            settings = _settings(facts, select, extend_select, ignore)
            result = _only(_run(facts, settings), keep)
        else:
            typer.echo(f"wutt: fixes were still changing the docs after {FIX_ROUNDS} rounds; please report this.",
                       err=True)
        typer.echo(f"Fixed {plural(total, 'problem')}.", err=True)
        _say_what_is_left(left_alone(facts, settings, result, unsafe_fixes))
    diags = result.diagnostics
    if statistics:
        rows = result.statistics()
        width = max([len(n) for _, n, _, _ in rows] + [4])
        typer.echo(f"{'code':6} {'name':{width}}  shown  ignored")
        for c, n, s, h in rows:
            typer.echo(f"{c:6} {n:{width}}  {s:5}  {h:7}")
    else:
        if out := FORMATTERS[output_format](diags, facts):
            typer.echo(out)
    raise typer.Exit(0 if exit_zero or not any(d.level == ERROR for d in diags) else 1)


# -- rules and configuration ---------------------------------------------------------


@app.command("rule")
def rule_cmd(key: Annotated[Optional[str], typer.Argument(help="A rule code or name.")] = None,
             all_: Annotated[bool, typer.Option("--all", help="List every rule.")] = False,
             fmt: Annotated[str, typer.Option("--format", help="table or md (for --all)")] = "table",
             test: Annotated[bool, typer.Option("--test", help="Run the rule's examples, or every rule's.")] = False,
             config: ConfigOpt = None):
    """Show a rule's documentation, or the whole catalogue, or test rules against their examples."""
    _one_of("--format", fmt, ("table", "md"))
    rules, settings = _rules_and_settings(config, all_needed=test)
    if test:
        _test_rules(rules, [rules.find(key)] if key else list(rules))
        return
    if all_:
        if fmt == "md":
            typer.echo(ruledocs.catalogue_markdown(rules), nl=False)
        else:
            typer.echo(ruledocs.catalogue_table(rules, settings))
        return
    if not key:
        _fail("give a rule code or name, or --all")
    cls = rules.find(key)
    if cls is None:
        _fail(f"unknown rule '{key}'")
    typer.echo(ruledocs.rule_text(cls, settings), nl=False)


def _rules_and_settings(config: Path | None, all_needed: bool = False) -> tuple[RuleSet, Settings | None]:
    """The project's rules and settings. Where there are none to read, a built-in rule has its documentation all the
    same, but with `all_needed`, wutt stops if it can't load the project's own rules."""
    rules = None
    if config is None and find_config(Path.cwd()) is None:
        return built_in(), None
    try:
        path, settings, lines = locate(config)
        rules = load_rules(path, settings, lines)
        return rules, Settings(rules, settings, path, lines)
    except ConfigError as e:
        if config is not None or (all_needed and rules is None):
            _fail(str(e))
        _say(f"wutt: {e}", err=True)
        return rules or built_in(), None


def _test_rules(rules: RuleSet, classes) -> None:
    from .examples import examples, run_example
    failed = 0
    for cls in classes:
        if cls is None:
            _fail("unknown rule")
        exs = examples(cls)
        problems = [] if {e.expect for e in exs} == {"fail", "pass"} else ["needs a fail and a pass example"]
        for i, ex in enumerate(exs, 1):
            try:
                found = run_example(cls, ex, rules)
            except CheckError as e:
                problems.append(f"example {i} ({ex.expect}): {e}")
                continue
            ok = (not found) if ex.expect == "pass" else (len(found) == ex.count if ex.count else bool(found))
            if not ok:
                problems.append(f"example {i} ({ex.expect}) got {plural(len(found), 'diagnostic')}")
        failed += bool(problems)
        _say(f"{cls.code} {cls.name}: " + ("; ".join(problems) if problems else f"{len(exs)} examples ok"))
    raise typer.Exit(1 if failed else 0)


@config_app.command("show")
def config_show(file: Annotated[Optional[Path], typer.Argument(help="A page; per-file settings apply.")] = None,
                config: ConfigOpt = None):
    """The effective level and options of every rule, and where each setting comes from."""
    facts = _load(config, own_rules=True)
    settings = _settings(facts)
    doc_rel = _doc_rel(facts, file) if file else None
    for cls in facts.rules:
        level, source = settings.explain(cls, doc_rel)
        opts = settings.options(cls)
        changed = {k: v for k, v in opts.model_dump(by_alias=True).items()
                   if v != cls.Options.model_fields[k.replace("-", "_")].default}
        extra = f"  {changed}" if changed else ""
        _say(f"{cls.code:6} {cls.name:30} {level:5}  {source}{extra}")


@config_app.command("schema")
def config_schema(glossary: Annotated[bool, typer.Option("--glossary", help="The schema of a term entry.")] = False,
                  config: ConfigOpt = None):
    """JSON Schemas for wutt.yaml, with every rule and its options, and for term entries."""
    typer.echo(json.dumps(schema.entry() if glossary else schema.config(_rules_and_settings(config)[0]), indent=2))


# -- reading aids ---------------------------------------------------------------------


@app.command()
def scope(target: Annotated[str, typer.Argument(help="PAGE or PAGE:LINE")], config: ConfigOpt = None):
    """What a reader knows at a point in a page, and how they came to know it."""
    facts = _load(config)
    head, _, tail = target.rpartition(":")
    path_s, line = (head, int(tail)) if tail.isdigit() else (target, None)
    doc_rel = _doc_rel(facts, Path(path_s))
    if doc_rel not in facts.pages:
        _fail(f"{path_s} is not a page of these docs")
    pf = facts.pages[doc_rel]
    known = facts.known_at(pf, line)
    reqs = sorted(facts.spine.predecessors(doc_rel))
    _say(f"{pf.rel}{'' if line is None else f':{line}'}  requires: {', '.join(reqs) or 'nothing'}")
    if known:
        typer.echo("\nKnown here:")
    for t in by_name(facts.terms[term_id] for term_id in known):
        _say(f"  {t.name} ({t.id}): {'; '.join(dict.fromkeys(known[t.id]))}")
    if unknown := by_name(t for t in facts.terms.values() if t.id not in known):
        typer.echo("\nNot known yet (define it, link it, mark it fwd:, or require its page):")
    for t in unknown:
        sites = facts.definitions.get(t.id)
        where = f"defined at {sites[0].where}" if sites else "no definition site"
        _say(f"  {t.name} ({t.id}): {one_line(t.summary, LONGEST)} [{where}]")


@app.command()
def ignores(paths: Annotated[Optional[list[Path]], typer.Argument(help="Only these files or folders.")] = None,
            config: ConfigOpt = None):
    """Every ignore marker and the text it covers, for a review pass."""
    facts = _load(config)
    keep = _keep(facts, paths)
    count = 0
    for pf in facts.pages.values():
        if not keep(pf.rel):
            continue
        if pf.page.ignore:
            _say(f"{pf.rel}: whole page ignores {', '.join(pf.page.ignore)} (front matter)", 2 * LONGEST)
            count += 1
        for m in pf.page.markers:
            if m.directive == "ignore-end":
                continue
            what = " ".join([*m.selectors, *(f'"{p}"' for p in m.phrases)]) or "every rule"
            comment = f"  -- {m.comment}" if m.comment else ""
            lines = pf.page.lines_ignored_by(m)
            covered = " ".join(b.text for b in pf.page.blocks if b.line in lines)[:100]
            _say(f"{pf.rel}:{m.line}: {m.directive} {what}{comment}", 2 * LONGEST)
            _say(f"    covers: {covered}")
            count += 1
    typer.echo(f"{plural(count, 'marker')}.")


@app.command()
def spine(fmt: Annotated[str, typer.Option("--format", help="list, mermaid or json")] = "list",
          config: ConfigOpt = None):
    """The reading-order graph, or one reading order through it."""
    _one_of("--format", fmt, ("list", "mermaid", "json"))
    facts = _load(config)
    g = facts.spine
    if fmt == "mermaid":
        typer.echo("graph TD")
        ids = {p: f"p{i}" for i, p in enumerate(sorted(g.nodes))}
        for p in sorted(g.nodes):
            _say(f'  {ids[p]}["{p}"]')
        for a, b in sorted(g.edges):
            typer.echo(f"  {ids[a]} --> {ids[b]}")
    elif fmt == "json":
        typer.echo(json.dumps({"pages": sorted(g.nodes), "requires": sorted([b, a] for a, b in g.edges)}, indent=2))
    else:
        if g.has_cycle():
            _fail("the reading order has a cycle; run `wutt check --select O105`")
        for p in g.order():
            reqs = sorted(g.predecessors(p))
            _say(f"{p}" + (f"  (after {', '.join(reqs)})" if reqs else ""))


# -- terms ---------------------------------------------------------------------------


@term_app.command("list")
def term_list(undetected: Annotated[bool, typer.Option("--undetected", help="Only the terms that wutt doesn't look "
                                                       "for in plain text, and why.")] = False,
              config: ConfigOpt = None):
    """Every term, or those that count only where a link marks them."""
    facts = _load(config)
    terms = by_name(facts.terms.values())
    if not terms:
        _say(f"There are no terms in {facts.config.glossary_folder}/ yet.")
        return
    if not undetected:
        for t in terms:
            _say(f"{t.name} ({t.id}) - {t.rel}")
        return
    uses = facts.unlooked_for()
    if not uses:
        typer.echo(f"wutt looks for {f'all {len(terms)} terms' if len(terms) > 1 else 'the only term'} in plain text.")
        return
    typer.echo(f"wutt doesn't look for {len(uses)} of {plural(len(terms), 'term')} in plain text. "
               f"{'They count' if len(uses) > 1 else 'It counts'} only where a link marks "
               f"{'them' if len(uses) > 1 else 'it'}:")
    found = sorted((t for t in terms if t.id in uses), key=lambda t: -len(uses[t.id]))
    for t in found:
        typer.echo()
        _say(f"{t.name} ({t.id}) - {t.rel}")
        for f in t.forms:
            name = f.written if f.literal is None else f'"{f.written}"'
            _say(f"  {name} {f.undetected}")
        typer.echo(f"  written without a link to the term: {_uses(uses[t.id])}")
    typer.echo(f"\nTo look for a term everywhere, repeat its name under `forms` in its entry, such as:\n"
               f"  - {{text: {one_line(found[0].name)}, detect: always}}\n"
               "Every use of the word then counts as the term, also where it means something else.")


def _uses(pages: list[str]) -> str:
    return f"{plural(len(pages), 'time')} on {plural(len(set(pages)), 'page')}" if pages else "never"


@term_app.command("show")
def term_show(key: Annotated[str, typer.Argument(help="Term ID or form")], config: ConfigOpt = None):
    """A term's entry, definition site, and where it is mentioned."""
    facts = _load(config)
    t = facts.terms.get(key) or next((t for t in facts.terms.values() if t.contains_form(key)), None)
    rejected = None
    if t is None:
        rejected = next((t for t in facts.terms.values() if any(f.matches(key) for f in t.rejects)), None)
        if rejected is None:
            _fail(f"no term '{key}'")
        t = rejected
    sites = facts.definitions.get(t.id, [])
    if rejected:
        _say(f"'{key}' is a rejected form of this term.")
    _say(f"{t.name} ({t.id}) - {t.rel}")
    _say(f"  summary: {t.summary}", 2 * LONGEST)
    _say("  forms: " + ", ".join(f"{f.written}{'' if f.detect else ' (marked only)'}" for f in t.forms))
    if not t.detected:
        typer.echo("  in plain text: wutt doesn't look for this term. Written without a link to it: "
                   f"{_uses(facts.unlooked_for()[t.id])}")
    if t.rejects:
        _say("  rejected: " + ", ".join(f.written for f in t.rejects))
    if t.deprecated:
        typer.echo(f"  deprecated{': use ' + t.replaced_by if t.replaced_by else ''}")
    _say(f"  defined at: {sites[0].where if sites else '(no definition site)'}")
    counts: dict[str, list[int]] = {}
    for m in facts.all_mentions():
        if m.term == t.id:
            c = counts.setdefault(m.page.rel, [0, 0])
            c[0] += 1
            c[1] += m.highlighted
    _say("  mentioned in: " + (", ".join(f"{p} ({n}, {h} highlighted)" for p, (n, h) in counts.items()) or "-"))


@term_app.command("new")
def term_new(term_id: Annotated[str, typer.Argument(help="The new term's ID, e.g. dma_queue")],
             name: Annotated[str, typer.Option(help="The display name")],
             summary: Annotated[str, typer.Option(help="One or two sentences")],
             form: Annotated[Optional[list[str]], typer.Option(help="A synonym (repeatable)")] = None,
             reject: Annotated[Optional[list[str]], typer.Option(help="A rejected form (repeatable)")] = None,
             config: ConfigOpt = None):
    """Write a validated term entry."""
    facts = _load(config)
    if not TERM_ID.fullmatch(term_id):
        _fail("a term ID uses lower-case letters, digits, '_', '.' or '-'")
    if term_id in facts.terms:
        _fail(f"'{term_id}' already exists at {facts.terms[term_id].rel}")
    data: dict = {"name": name, "summary": summary}
    if form:
        data["forms"] = list(form)
    if reject:
        data["reject"] = list(reject)
    try:
        path = term_edits.create(facts, term_id, data)
    except (term_edits.UnreadableEntry, LeadsOut) as e:
        _fail(str(e))
    except ValidationError as e:
        _fail("; ".join(err["msg"] for err in e.errors()))
    typer.echo(f"Wrote {path.relative_to(facts.root).as_posix()}.")


@term_app.command("rename")
def term_rename(old: Annotated[str, typer.Argument(help="The current ID")],
                new: Annotated[str, typer.Argument(help="The new ID")], config: ConfigOpt = None):
    """Change a term ID in the glossary and in every link."""
    facts = _load(config)
    if old not in facts.terms:
        _fail(f"no term '{old}'")
    if new in facts.terms or not TERM_ID.fullmatch(new):
        _fail(f"'{new}' already exists or isn't a valid ID")
    try:
        changed = term_edits.rename(facts, old, new)
    except (term_edits.UnreadableEntry, LeadsOut) as e:
        _fail(str(e))
    typer.echo(f"Renamed {old} to {new}: {plural(changed, 'link')} updated.")
    if left := term_edits.still_named(_load(config), old):
        _say(f"wutt: {plural(len(left), 'place')} still {'names' if len(left) == 1 else 'name'} {old}, so change "
                   f"{'it' if len(left) == 1 else 'them'} by hand: {', '.join(left)}", err=True)
        raise typer.Exit(1)


@term_app.command("deprecate")
def term_deprecate(term_id: Annotated[str, typer.Argument(help="The term to retire")],
                   by: Annotated[Optional[str], typer.Option("--by", help="The term that replaces it")] = None,
                   config: ConfigOpt = None):
    """Mark a term as deprecated, optionally in favour of another."""
    facts = _load(config)
    if term_id not in facts.terms:
        _fail(f"no term '{term_id}'")
    if by is not None and by not in facts.terms:
        _fail(f"no term '{by}'")
    try:
        term_edits.deprecate(facts, facts.terms[term_id], by)
    except LeadsOut as e:
        _fail(str(e))
    typer.echo(f"Deprecated {term_id}" + (f" in favour of {by}." if by else "."))


# -- output ----------------------------------------------------------------------------


@app.command("render")
def render_cmd(out: Annotated[Path, typer.Option("--out", "-o", help="Output folder. wutt replaces only a folder "
                                                 "it wrote.")] = Path("build/docs"),
               config: ConfigOpt = None):
    """Write the docs as standard Markdown or HTML, with a glossary page. Unstable: any release may change it."""
    facts = _load(config)
    problem = f"it {OUTSIDE}" if leads_out(out, facts.root, facts.config) else unsafe_target(facts, out.resolve())
    if problem:
        _fail(f"won't write to {out.as_posix()}: {problem}")
    if found := from_elsewhere(facts):
        it = "it" if len(found) == 1 else "each"
        _fail(f"won't publish {', '.join(found)}: {it} {OUTSIDE}. Replace {it} with a copy, or remove {it}.")
    written = render(facts, out.resolve())
    typer.echo(f"Wrote {plural(len(written), 'file')} to {out}.")


@app.command()
def export(kind: Annotated[str, typer.Argument(help="json")],
           out: Annotated[Optional[Path], typer.Option("--out", "-o", help="Write to this file instead of the "
                                                       "terminal")] = None,
           config: ConfigOpt = None):
    """Export the terms, the reading order and the links between pages as JSON."""
    _one_of("export", kind, ("json",))
    facts = _load(config)
    data = {"version": JSON_VERSION,
            "terms": {t.id: {"name": t.name, "summary": t.summary,
                             "forms": [f.source for f in t.forms], "reject": [f.source for f in t.rejects],
                             "deprecated": t.entry.deprecated,
                             "defined_at": facts.definitions[t.id][0].where if t.id in facts.definitions else None}
                      for t in facts.terms.values()},
            "spine": sorted([b, a] for a, b in facts.spine.edges),
            "links": sorted([a, b] for a, b in facts.link_graph.edges)}
    text = json.dumps(data, indent=2)
    if out is None:
        typer.echo(text)
    else:
        with _writing(out):
            out.parent.mkdir(parents=True, exist_ok=True)
            files.write(out, text + "\n")


# -- plugins ---------------------------------------------------------------------------


PLUGIN_WARNING = """\
A plugin is Python code, and it runs with all your permissions. After you register it, wutt runs it in every project
that lists it in wutt.yaml, also from the hooks of an agent. Register it only if you trust its source.
"""


@plugin_app.command("add")
def plugin_add(path: Annotated[Path, typer.Argument(help="A Python file, or a folder with an __init__.py")],
               yes: Annotated[bool, typer.Option("--yes", "-y", help="Don't ask, for example in CI.")] = False):
    """Let wutt run a plugin on this computer. Repeat this after each change of the plugin."""
    name = path.as_posix()
    try:
        plugin = registry.read(path.resolve())
    except registry.NotAPlugin as e:
        _fail(f"{name} {e}")
    if registry.find(plugin):
        typer.echo(f"{name} is already registered.")
        return
    typer.echo(PLUGIN_WARNING)
    typer.echo(_contents(plugin, name))
    if not yes:
        try:
            yes = typer.confirm("Register it?")
        except typer.Abort:   # there is nobody to ask
            typer.echo()
    if not yes:
        typer.echo("Nothing was registered.")
        raise typer.Exit(1)
    with _writing(registry.home()):
        registry.add(plugin)
    typer.echo(f"Registered {name}.")


def _contents(plugin: registry.Plugin, name: str) -> str:
    """What the user is asked to trust: the files, or what has changed in them since the last time."""
    before = registry.earlier(plugin)
    if before is None:
        lines = [f"{name} is new on this computer. It has {plural(len(plugin.files), 'file')}:"]
        return "\n".join([*lines, *(f"  {one_line(rel)} ({plural(len(content.splitlines()), 'line')})"
                                    for rel, content in sorted(plugin.files.items()))])
    old, new = before.files(), plugin.files
    lines = [f"{name} has changed since you registered it on {before.added}:"]
    for rel in sorted(old.keys() | new.keys()):
        a, b = (_lines(f.get(rel, b"")) for f in (old, new))
        lines += difflib.unified_diff(a, b, f"before/{one_line(rel)}", f"now/{one_line(rel)}", lineterm="")
    return "\n".join(lines if len(lines) > 1 else [*lines, "  Only empty files or the ends of lines are different."])


def _lines(content: bytes) -> list[str]:
    text = content.decode("utf-8", "backslashreplace").replace("\r\n", "\n")
    return [one_line(line) for line in text.split("\n")]


@plugin_app.command("list")
def plugin_list():
    """Every registered plugin, and whether it has changed since."""
    versions: dict[Path, list[registry.Registered]] = {}
    for r in registry.registered():
        versions.setdefault(r.path, []).append(r)
    for path, found in versions.items():
        _say(f"{path} - registered on {found[-1].added}{_state(path)}")
    if not versions:
        typer.echo("No plugins are registered on this computer.")


def _state(path: Path) -> str:
    try:
        return "" if registry.find(registry.read(path)) else ", and has changed since"
    except (registry.NotAPlugin, OSError):
        return ", and is no longer there"


@plugin_app.command("remove")
def plugin_remove(path: Annotated[Path, typer.Argument(help="The plugin's path, also if it is gone")]):
    """Stop wutt from running a plugin on this computer. The plugin's own files stay."""
    if not registry.remove(path.resolve()):
        _fail(f"no plugin from {path.as_posix()} is registered")
    typer.echo(f"wutt no longer runs {path.as_posix()}.")


# -- setup and hooks -------------------------------------------------------------------


CommandOpt = Annotated[Optional[str], typer.Option("--command", help="How the agent runs wutt, relative to the "
                                                   "project, e.g. .venv/bin/wutt. By default, the wutt that runs now "
                                                   "if it is inside the project, else `wutt`.")]


@app.command()
def init(agent: Annotated[Optional[str], typer.Option(help="Also set up this agent: "
                                                                   f"{', '.join(AGENTS)}")] = None,
         docs: Annotated[Optional[str], typer.Option(help="The docs folder; docs by default")] = None,
         command: CommandOpt = None):
    """Create wutt.yaml and the glossary folder in the current folder."""
    if agent is not None:
        _one_of("--agent", agent, tuple(AGENTS))
    root = Path.cwd()
    chosen = AGENTS[agent] if agent else None
    try:
        command = command or skill.default_command(root)
        settings = install.settings_with_hooks(root, chosen, command) if chosen else {}   # a problem changes nothing
        if install.create_config(root, docs):
            typer.echo(f"Created {CONFIG_NAME}.")
        if chosen:
            _init_agent(root, chosen, settings, command)
    except ConfigError as e:
        _fail(str(e))


def _init_agent(root: Path, agent: Agent, settings: dict, command: str) -> None:
    install.write_agent_settings(root, agent, settings)
    typer.echo(f"Installed hooks in {agent.settings_file}{agent.after_install}")
    path = f"{agent.skills}/wutt/SKILL.md"
    if install.install_skill(root, agent, command):
        typer.echo(f"Installed the wutt skill in {path}.")
    else:
        typer.echo(f"Kept {path}; `wutt skill install` replaces it.")


ReviewOpt = Annotated[bool, typer.Option("--review/--no-review", help="At stop, ask the agent to look for names in "
                                        "its text that a newcomer wouldn't know.")]


@app.command("hook")
def hook_cmd(agent: Annotated[str, typer.Argument(help=f"The agent that runs the hook: {', '.join(AGENTS)}")],
             event: Annotated[str, typer.Option(help="pre-shell, post-edit or stop")], review: ReviewOpt = True):
    """Answer an agent's hook: read its JSON on stdin, and tell the agent what is wrong in the docs."""
    # The exit code is never 2 for a mistake in the hook's setup or in wutt: it would hold the agent.
    if agent not in AGENTS:
        typer.echo(f"wutt: hook: '{agent}' is not one of {', '.join(AGENTS)}", err=True)
        raise typer.Exit(1)
    try:
        code = hooks.answer(AGENTS[agent], event, sys.stdin.read(), review)
    except Exception:
        traceback.print_exc()
        code = 1
    raise typer.Exit(code)


@skill_app.command("show")
def skill_show(command: CommandOpt = None, config: ConfigOpt = None):
    """Print the skill for this project."""
    facts = _load(config)
    typer.echo(skill.render(facts, command or skill.default_command(facts.root)), nl=False)


@skill_app.command("install")
def skill_install(folder: Annotated[Optional[Path], typer.Option("--dir", help="The skills folder; by default "
                                                                  "each one in the project with a copy, or "
                                                                  ".claude/skills")] = None,
                  command: CommandOpt = None, config: ConfigOpt = None):
    """Write the skill to DIR/wutt/SKILL.md, replacing an earlier copy."""
    facts = _load(config)
    for target in [folder] if folder else skill.installed(facts.root):
        if not folder:   # else the user has named the place
            try:
                make_sure_it_stays(skill.path_in(target), facts.root, facts.config)
            except LeadsOut as e:
                _fail(str(e))
        with _writing(skill.path_in(target)):
            path = skill.install(facts, target, command or skill.default_command(facts.root))
        typer.echo(f"Wrote {path}.")


@skill_app.command("context")
def skill_context(skill_version: Annotated[Optional[str], typer.Option(help="The wutt version that wrote the "
                                                                       "skill")] = None,
                  config: ConfigOpt = None):
    """This project's state, rules and terms, which the skill shows when it loads. Always exits with 0."""
    # A failing command would stop Claude Code from loading the skill at all, conventions included.
    try:
        typer.echo(skill.context(config, skill_version))
    except Exception as e:
        _say(f"wutt couldn't describe this project: {e}")


def main() -> None:
    for stream, errors in ((sys.stdin, "replace"), (sys.stdout, "backslashreplace"), (sys.stderr, "backslashreplace")):
        if isinstance(stream, io.TextIOWrapper):   # agents write and read UTF-8, but Windows gives pipes another one
            stream.reconfigure(encoding="utf-8", errors=errors)
    try:
        app()
    except Exception:
        traceback.print_exc()
        sys.exit(2)   # 1 would say that the docs have errors
