"""Command-line interface."""

from __future__ import annotations

import io
import json
import os
import sys
import traceback
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, NoReturn, Optional

import typer
from pydantic import ValidationError
from ruamel.yaml import YAML

from . import __version__, files, hooks, ruledocs, schema, skill
from . import rules as registry
from .config import CONFIG_NAME, CheckError, Config, ConfigError, Settings, find_config, load_config
from .diagnostics import ERROR, FORMATTERS, JSON_VERSION, plural
from .engine import Result, apply_fixes, run
from .facts import Facts, load, load_rules, locate
from .glossary import TERM_ID, Entry
from .render import render, unsafe_target

app = typer.Typer(add_completion=False, no_args_is_help=True,
                  help="wutt: lint documentation against its glossary.")
term_app = typer.Typer(no_args_is_help=True, help="Inspect and change glossary terms.")
config_app = typer.Typer(no_args_is_help=True, help="Inspect the configuration.")
hook_app = typer.Typer(no_args_is_help=True, help="Adapters for agent hooks.")
skill_app = typer.Typer(no_args_is_help=True, help="The agent skill: how to write docs that wutt checks.")
app.add_typer(term_app, name="term")
app.add_typer(config_app, name="config")
app.add_typer(hook_app, name="hook")
app.add_typer(skill_app, name="skill")

FIX_ROUNDS = 10
HOOK_FILES = {"claude": ".claude/settings.json", "codex": ".codex/hooks.json", "antigravity": ".agents/hooks.json"}
HOOKS = {   # the agent's event, wutt's name for it, and the tools it is for
    "claude": [("PostToolUse", "post-edit", "Edit|Write|Bash|PowerShell"),
               ("PostToolUseFailure", "post-edit", "Bash|PowerShell"),    # a failing command may have changed a page
               ("Stop", "stop", None)],
    "codex": [("PreToolUse", "pre-shell", "Bash"),                        # Codex doesn't say how long a command ran
              ("PostToolUse", "post-edit", "apply_patch|Bash"),
              ("Stop", "stop", None)],
    "antigravity": [("PreToolUse", "pre-shell", "run_command"),           # nor does Antigravity
                    ("PostToolUse", "post-edit", "write_file|edit_file|run_command"),
                    ("Stop", "stop", None)]}
OLD_MATCHERS = ("Edit|Write", "apply_patch")   # what wutt 0.9 wrote, before the hooks saw shell commands
ConfigOpt = Annotated[Optional[Path], typer.Option("--config", "-c", help=f"Path to {CONFIG_NAME}.")]


def _fail(msg: str) -> NoReturn:
    typer.echo(f"wutt: {msg}", err=True)
    raise typer.Exit(2)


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


def _load(config: Path | None) -> Facts:
    try:
        return load(config)
    except ConfigError as e:
        _fail(str(e))


def _split(values: list[str] | None) -> list[str]:
    return [x.strip() for v in values or [] for x in v.split(",") if x.strip()]


def _settings(facts: Facts, select=None, extend_select=None, ignore=None) -> Settings:
    try:
        return Settings(facts.config, facts.config_path, facts.config_lines, _split(select), _split(extend_select),
                        _split(ignore))
    except ConfigError as e:
        _fail(str(e))


def _run(facts: Facts, settings: Settings) -> Result:
    try:
        return run(facts, settings)
    except CheckError as e:
        _fail(str(e))


def _keep(facts: Facts, paths: list[Path] | None):
    if not paths:
        return lambda rel: True
    rels = []
    for p in paths:
        if not p.exists():
            _fail(f"there is no file or folder '{p.as_posix()}'")
        for q in (_lexical(p), p.resolve()):   # a symlinked page goes by its place in the docs
            if q.is_relative_to(facts.root):
                rels.append(q.relative_to(facts.root).as_posix())
    return lambda rel: any(r == "." or rel == r or rel.startswith(r + "/") for r in rels)


def _lexical(path: Path) -> Path:
    """The absolute path with `..` removed and the folder resolved, but not a link in the last place."""
    p = Path(os.path.abspath(path))
    return p.parent.resolve() / p.name


def _only(result: Result, keep) -> Result:
    return Result([d for d in result.diagnostics if keep(d.file)], [(d, m) for d, m in result.ignored if keep(d.file)])


def _doc_rel(facts: Facts, path: Path) -> str | None:
    p = _lexical(path)
    docs = (facts.root / facts.config.docs).resolve()
    if not p.exists():
        p = _lexical(docs / path)
    return p.relative_to(docs).as_posix() if p.is_relative_to(docs) else None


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
    facts = _load(config)
    settings = _settings(facts, select, extend_select, ignore)
    for problem in settings.not_run():   # a check that skipped a rule must not look like one that passed it
        typer.echo(f"wutt: {problem}", err=True)
    keep = _keep(facts, paths)
    result = _only(_run(facts, settings), keep)
    if diff:
        n, text = apply_fixes(facts, settings, result, unsafe=unsafe_fixes, write=False)
        typer.echo(text, nl=False)
        typer.echo(f"Would fix {plural(n, 'problem')}.", err=True)
        raise typer.Exit(1 if n else 0)
    if fix:
        total = 0
        for _ in range(FIX_ROUNDS):  # one fix can make another possible, so repeat until nothing is left
            n, _ = apply_fixes(facts, settings, result, unsafe=unsafe_fixes, write=True)
            if not n:
                break
            total += n
            facts = _load(config)
            settings = _settings(facts, select, extend_select, ignore)
            result = _only(_run(facts, settings), keep)
        else:
            typer.echo(f"wutt: fixes were still changing the docs after {FIX_ROUNDS} rounds; please report this.",
                       err=True)
        typer.echo(f"Fixed {plural(total, 'problem')}.", err=True)
    diags = result.diagnostics
    if statistics:
        rows = [(c, n, s, h) for c, n, s, h in result.statistics()]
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
    registry.load_builtin()
    settings = None
    try:
        facts = load(config)
        settings = Settings(facts.config, facts.config_path, facts.config_lines)
    except ConfigError:
        pass
    if test:
        _test_rules([registry.REGISTRY.get(key.upper()) or registry.BY_NAME.get(key)] if key else
                    list(registry.REGISTRY.values()))
        return
    if all_:
        typer.echo(ruledocs.catalogue_markdown() if fmt == "md" else ruledocs.catalogue_table(settings), nl=fmt != "md")
        return
    if not key:
        _fail("give a rule code or name, or --all")
    cls = registry.REGISTRY.get(key.upper()) or registry.BY_NAME.get(key)
    if cls is None:
        _fail(f"unknown rule '{key}'")
    typer.echo(ruledocs.rule_text(cls, settings), nl=False)


def _test_rules(classes) -> None:
    from .examples import examples, run_example
    failed = 0
    for cls in classes:
        if cls is None:
            _fail("unknown rule")
        exs = examples(cls)
        problems = [] if {e.expect for e in exs} == {"fail", "pass"} else ["needs a fail and a pass example"]
        for i, ex in enumerate(exs, 1):
            try:
                found = run_example(cls, ex)
            except CheckError as e:
                problems.append(f"example {i} ({ex.expect}): {e}")
                continue
            ok = (not found) if ex.expect == "pass" else (len(found) == ex.count if ex.count else bool(found))
            if not ok:
                problems.append(f"example {i} ({ex.expect}) got {plural(len(found), 'diagnostic')}")
        failed += bool(problems)
        typer.echo(f"{cls.code} {cls.name}: " + ("; ".join(problems) if problems else f"{len(exs)} examples ok"))
    raise typer.Exit(1 if failed else 0)


@config_app.command("show")
def config_show(file: Annotated[Optional[Path], typer.Argument(help="A page; per-file settings apply.")] = None,
                config: ConfigOpt = None):
    """The effective level and options of every rule, and where each setting comes from."""
    facts = _load(config)
    settings = _settings(facts)
    doc_rel = _doc_rel(facts, file) if file else None
    for cls in registry.catalogue():
        level, source = settings.explain(cls, doc_rel)
        try:
            opts = settings.options(cls)
        except ConfigError as e:
            _fail(str(e))
        changed = {k: v for k, v in opts.model_dump(by_alias=True).items()
                   if v != cls.Options.model_fields[k.replace("-", "_")].default}
        extra = f"  {changed}" if changed else ""
        typer.echo(f"{cls.code:6} {cls.name:30} {level:5}  {source}{extra}")


@config_app.command("schema")
def config_schema(glossary: Annotated[bool, typer.Option("--glossary", help="The schema of a term entry.")] = False,
                  config: ConfigOpt = None):
    """JSON Schemas for wutt.yaml, with every rule and its options, and for term entries."""
    if not glossary:
        try:
            path, settings, _ = locate(config)
            load_rules(path.parent, settings)
        except ConfigError as e:
            if config or find_config(Path.cwd()):   # without a project, there are only the built-in rules
                typer.echo(f"wutt: this schema has only the built-in rules, because {e}", err=True)
            registry.load_builtin()
    typer.echo(json.dumps(schema.entry() if glossary else schema.config(), indent=2))


# -- reading aids ---------------------------------------------------------------------


@app.command()
def scope(target: Annotated[str, typer.Argument(help="PAGE or PAGE:LINE")], config: ConfigOpt = None):
    """What a reader knows at a point in a page, and how they came to know it."""
    facts = _load(config)
    head, _, tail = target.rpartition(":")
    path_s, line = (head, int(tail)) if tail.isdigit() else (target, 10 ** 9)
    doc_rel = _doc_rel(facts, Path(path_s))
    if doc_rel not in facts.pages:
        _fail(f"{path_s} is not a page of these docs")
    pf = facts.pages[doc_rel]
    known = facts.known_at(pf, line)
    reqs = sorted(facts.spine.predecessors(doc_rel))
    typer.echo(f"{pf.rel}{'' if line == 10 ** 9 else f':{line}'}  requires: {', '.join(reqs) or 'nothing'}")
    typer.echo("\nKnown here:")
    for t in sorted((facts.terms[x] for x in known), key=lambda t: t.name.lower()):
        typer.echo(f"  {t.name} ({t.id}): {'; '.join(dict.fromkeys(known[t.id]))}")
    typer.echo("\nNot known yet (define it, link it, mark it fwd:, or require its page):")
    for t in sorted((t for t in facts.terms.values() if t.id not in known), key=lambda t: t.name.lower()):
        sites = facts.definitions.get(t.id)
        where = f"defined at {sites[0].where}" if sites else "no definition site"
        typer.echo(f"  {t.name} ({t.id}): {t.summary} [{where}]")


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
            typer.echo(f"{pf.rel}: whole page ignores {', '.join(pf.page.ignore)} (front matter)")
            count += 1
        for m in pf.page.markers:
            if m.directive == "ignore-end":
                continue
            what = " ".join([*m.selectors, *(f'"{p}"' for p in m.phrases)]) or "every rule"
            comment = f"  -- {m.comment}" if m.comment else ""
            if m.block is not None:
                lo, hi = m.block.line, m.block.end_line
            elif m.directive == "ignore-start":
                lo, hi = m.line, next((e.line for e in pf.page.markers if e.directive == "ignore-end" and
                                       e.line > m.line), len(pf.page.line_starts))
            else:
                lo, hi = m.next_lines or (m.line, m.line)
            covered = " ".join(b.text for b in pf.page.blocks if lo <= b.line <= hi)[:100]
            typer.echo(f"{pf.rel}:{m.line}: {m.directive} {what}{comment}\n    covers: {covered}")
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
            typer.echo(f'  {ids[p]}["{p}"]')
        for a, b in sorted(g.edges):
            typer.echo(f"  {ids[a]} --> {ids[b]}")
    elif fmt == "json":
        typer.echo(json.dumps({"pages": sorted(g.nodes), "requires": sorted([b, a] for a, b in g.edges)}, indent=2))
    else:
        if g.has_cycle():
            _fail("the reading order has a cycle; run `wutt check --select O105`")
        for p in g.order():
            reqs = sorted(g.predecessors(p))
            typer.echo(f"{p}" + (f"  (after {', '.join(reqs)})" if reqs else ""))


# -- terms ---------------------------------------------------------------------------


def _yaml() -> YAML:
    y = YAML()
    y.default_flow_style = False
    y.width = 4096
    return y


@term_app.command("list")
def term_list(undetected: Annotated[bool, typer.Option("--undetected", help="Only the terms that wutt doesn't look "
                                                       "for in plain text, and why.")] = False,
              config: ConfigOpt = None):
    """Every term, or those that count only where a link marks them."""
    facts = _load(config)
    terms = sorted(facts.terms.values(), key=lambda t: t.name.lower())
    if not terms:
        folder = (facts.config.glossary or f"{facts.config.docs}/glossary").rstrip("/")
        typer.echo(f"There are no terms in {folder}/ yet.")
        return
    if not undetected:
        for t in terms:
            typer.echo(f"{t.name} ({t.id}) - {t.rel}")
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
        typer.echo(f"\n{t.name} ({t.id}) - {t.rel}")
        for f in t.forms:
            quote = '"' if f.literal else "/"
            typer.echo(f"  {quote}{f.source}{quote} {f.undetected}")
        typer.echo(f"  written without a link to the term: {_uses(uses[t.id])}")
    typer.echo(f"\nTo look for a term everywhere, repeat its name under `forms` in its entry, such as:\n"
               f"  - {{text: {found[0].name}, detect: always}}\n"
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
        typer.echo(f"'{key}' is a rejected form of this term.")
    typer.echo(f"{t.name} ({t.id}) - {t.rel}")
    typer.echo(f"  summary: {t.summary}")
    typer.echo("  forms: " + ", ".join(f"{f.source if f.literal else '/' + f.source + '/'}"
                                       f"{'' if f.detect else ' (marked only)'}" for f in t.forms))
    if not t.detected:
        typer.echo("  in plain text: wutt doesn't look for this term. Written without a link to it: "
                   f"{_uses(facts.unlooked_for()[t.id])}")
    if t.rejects:
        typer.echo("  rejected: " + ", ".join(f.source if f.literal else f"/{f.source}/" for f in t.rejects))
    if t.deprecated:
        typer.echo(f"  deprecated{': use ' + t.replaced_by if t.replaced_by else ''}")
    typer.echo(f"  defined at: {sites[0].where if sites else '(no definition site)'}")
    counts: dict[str, list[int]] = {}
    for m in facts.all_mentions():
        if m.term == t.id:
            c = counts.setdefault(m.page.rel, [0, 0])
            c[0] += 1
            c[1] += m.highlighted
    typer.echo("  mentioned in: " + (", ".join(f"{p} ({n}, {h} highlighted)" for p, (n, h) in counts.items()) or "-"))


@term_app.command("new")
def term_new(term_id: Annotated[str, typer.Argument(help="The new term's ID, e.g. dma_queue")],
             name: Annotated[str, typer.Option(help="The display name")],
             summary: Annotated[str, typer.Option(help="One or two sentences")],
             form: Annotated[Optional[list[str]], typer.Option(help="A synonym (repeatable)")] = None,
             reject: Annotated[Optional[list[str]], typer.Option(help="A rejected form (repeatable)")] = None,
             config: ConfigOpt = None):
    """Write a validated term entry."""
    facts = _load(config)
    if not TERM_ID.match(term_id):
        _fail("a term ID uses lower-case letters, digits, '_', '.' or '-'")
    if term_id in facts.terms:
        _fail(f"'{term_id}' already exists at {facts.terms[term_id].rel}")
    data: dict = {"name": name, "summary": summary}
    if form:
        data["forms"] = list(form)
    if reject:
        data["reject"] = list(reject)
    try:
        Entry.model_validate(data)
    except ValidationError as e:
        _fail("; ".join(err["msg"] for err in e.errors()))
    folder = facts.root / (facts.config.glossary or f"{facts.config.docs}/glossary")
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{term_id}.yaml"
    with path.open("w", encoding="utf-8") as fh:
        _yaml().dump(data, fh)
    typer.echo(f"Wrote {path.relative_to(facts.root).as_posix()}.")


@term_app.command("rename")
def term_rename(old: Annotated[str, typer.Argument(help="The current ID")],
                new: Annotated[str, typer.Argument(help="The new ID")], config: ConfigOpt = None):
    """Change a term ID in the glossary and in every link."""
    facts = _load(config)
    if old not in facts.terms:
        _fail(f"no term '{old}'")
    if new in facts.terms or not TERM_ID.match(new):
        _fail(f"'{new}' already exists or isn't a valid ID")
    changed = 0
    for pf in facts.pages.values():
        source = pf.page.source
        edits = []
        for block in pf.page.blocks:
            for link in block.links:
                if link.kind in ("def", "term", "fwd") and link.target == old and link.id_start >= 0:
                    span = source[link.id_start:link.id_end]
                    edits.append((link.id_start, link.id_end, span[: len(span) - len(old)] + new))
        edits += [(r.id_end - len(old), r.id_end, new) for r in pf.page.references if r.target == old]
        for s, e, r in sorted(set(edits), reverse=True):
            source = source[:s] + r + source[e:]
        if edits:
            files.write(pf.page.path, source)
            changed += len(edits)
    for other in facts.terms.values():
        if other.replaced_by == old:
            _set_deprecated(other.path, new)
    t = facts.terms[old]
    t.path.rename(t.path.with_name(f"{new}.yaml"))
    typer.echo(f"Renamed {old} to {new}: {plural(changed, 'link')} updated.")
    left = [f"{pf.rel}:{pf.page.position(link.src_start)[0]}" for pf in _load(config).pages.values()
            for _, link in pf.unknown if link.target == old]
    if left:
        typer.echo(f"wutt: {plural(len(left), 'link')} still {'names' if len(left) == 1 else 'name'} {old}, so change "
                   f"{'it' if len(left) == 1 else 'them'} by hand: {', '.join(left)}", err=True)
        raise typer.Exit(1)


def _set_deprecated(path: Path, value: str | bool) -> None:
    y = YAML(typ="rt")
    data = y.load(files.read(path))
    data["deprecated"] = value
    text = io.StringIO()
    y.dump(data, text)
    files.write(path, text.getvalue())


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
    _set_deprecated(facts.terms[term_id].path, by or True)
    typer.echo(f"Deprecated {term_id}" + (f" in favour of {by}." if by else "."))


# -- output ----------------------------------------------------------------------------


@app.command("render")
def render_cmd(out: Annotated[Path, typer.Option("--out", "-o", help="Output folder. wutt replaces only a folder "
                                                 "it wrote.")] = Path("build/docs"),
               config: ConfigOpt = None):
    """Write the docs as standard Markdown or HTML, with a glossary page. Unstable: any release may change it."""
    facts = _load(config)
    problem = unsafe_target(facts, out.resolve())
    if problem:
        _fail(f"won't write to {out}: {problem}")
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
        out.write_text(text + "\n", encoding="utf-8")


# -- setup and hooks -------------------------------------------------------------------


CommandOpt = Annotated[Optional[str], typer.Option("--command", help="How the agent runs wutt, relative to the "
                                                   "project, e.g. .venv/bin/wutt. By default, the wutt that runs now "
                                                   "if it is inside the project, else `wutt`.")]


@app.command()
def init(agent: Annotated[Optional[str], typer.Option(help="Also set up this agent: claude, codex or "
                                                                   "antigravity")] = None,
         docs: Annotated[Optional[str], typer.Option(help="The docs folder; docs by default")] = None,
         command: CommandOpt = None):
    """Create wutt.yaml and the glossary folder in the current folder."""
    if agent is not None:
        _one_of("--agent", agent, tuple(HOOK_FILES))
    root = Path.cwd()
    settings = _hook_settings(root / HOOK_FILES[agent]) if agent else {}   # first: a problem here must change nothing
    cfg = root / CONFIG_NAME
    if cfg.exists():
        try:
            config, _ = load_config(cfg)
        except ConfigError as e:
            _fail(str(e))
        if docs is not None and docs != config.docs:
            _fail(f"{CONFIG_NAME} exists and its docs folder is '{config.docs}'; change it there")
    else:
        config = Config.model_validate({"docs": docs or "docs"})
        cfg.write_text(f"version: 1\ndocs: {config.docs}\n", encoding="utf-8")
        typer.echo(f"Created {CONFIG_NAME}.")
    (root / (config.glossary or f"{config.docs}/glossary")).mkdir(parents=True, exist_ok=True)
    if agent:
        _init_agent(root, agent, settings, command or skill.default_command(root))


def _hook_settings(path: Path) -> dict:
    if not path.is_file():
        return {}
    name = f"{path.parent.name}/{path.name}"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as e:
        _fail(f"{name} isn't plain JSON, so wutt can't add its hooks: {e}")
    if not isinstance(data, dict):
        _fail(f"{name} isn't a JSON object, so wutt can't add its hooks")
    return data


def _init_agent(root: Path, agent: str, data: dict, command: str) -> None:
    hooks_cfg = _hook_events(agent, data)
    for event, name, matcher in HOOKS[agent]:
        run = f"wutt hook {agent} --event {name}"
        hook = {"type": "command", "command": _from_project(root, agent, command) + run[4:]}
        existing = hooks_cfg.setdefault(event, [])
        found = [(e, h) for e in existing for h in e.get("hooks", [e]) if run in h.get("command", "")]
        for old, ours in found:
            if old.get("matcher") in OLD_MATCHERS:   # the user may have other hooks in this entry, so take ours out
                hook = ours
                old["hooks"].remove(ours)
                if not old["hooks"]:
                    existing.remove(old)
                found = []
        if not found:
            existing.append({"matcher": matcher, "hooks": [hook]} if matcher else
                            hook if agent == "antigravity" else {"hooks": [hook]})
    if agent == "claude":
        # The skill pre-approves read-only wutt commands, so Claude Code asks before the agent loads it.
        allow = data.setdefault("permissions", {}).setdefault("allow", [])
        if "Skill(wutt)" not in allow:
            allow.append("Skill(wutt)")
    settings = root / HOOK_FILES[agent]
    settings.parent.mkdir(exist_ok=True)
    settings.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    typer.echo(f"Installed hooks in {HOOK_FILES[agent]}" + (
        ", and allowed the agent to load the skill." if agent == "claude" else
        ". Codex runs them after you trust the project and approve them with /hooks in Codex." if agent == "codex" else
        ". Antigravity runs them once you trust the project's folder."))
    folder = skill.FOLDERS[agent]
    if (root / folder / "wutt" / "SKILL.md").exists():
        typer.echo(f"Kept {folder}/wutt/SKILL.md; `wutt skill install` replaces it.")
    else:
        skill.install(_load(root / CONFIG_NAME), root / folder, command)
        typer.echo(f"Installed the wutt skill in {folder}/wutt/SKILL.md.")


def _hook_events(agent: str, data: dict) -> dict:
    """The part of an agent's settings that lists hooks by event."""
    if agent != "antigravity":
        return data.setdefault("hooks", {})
    # There, every group of hooks has a name, which the user may have changed.
    ours = [group for group in data.values() if f"wutt hook {agent}" in json.dumps(group)]
    return ours[0] if ours else data.setdefault("wutt", {})


def _from_project(root: Path, agent: str, command: str) -> str:
    """The command for a hook, which may start in any folder of the project."""
    if "/" not in command or command.startswith(("/", "~")):
        return command
    if agent == "claude":
        return f'"$CLAUDE_PROJECT_DIR"/{command}'
    if agent == "antigravity":   # it runs a hook in the folder of its hooks.json
        path = f"../{command}"
        return path.replace("/", "\\") if os.name == "nt" else path
    top = next((d for d in [root, *root.parents] if (d / ".git").exists()), None)
    if top is None or os.name == "nt":   # without Git, Codex reads the hooks only when it starts in this folder
        return command
    return "/".join(['"$(git rev-parse --show-toplevel)"', *root.relative_to(top).parts, command])


ReviewOpt = Annotated[bool, typer.Option("--review/--no-review", help="At stop, ask the agent to look for names in "
                                        "its text that a newcomer wouldn't know.")]


def _answer(hook: Callable[[str, str, bool], int], event: str, review: bool) -> NoReturn:
    try:
        code = hook(event, sys.stdin.read(), review)
    except Exception:
        traceback.print_exc()
        code = 1   # not 2, which would hold the agent for a mistake of wutt's
    raise typer.Exit(code)


@hook_app.command("claude")
def hook_claude(event: Annotated[str, typer.Option(help="post-edit or stop")], review: ReviewOpt = True):
    """Claude Code hook: reads the hook JSON on stdin."""
    _answer(hooks.claude, event, review)


@hook_app.command("codex")
def hook_codex(event: Annotated[str, typer.Option(help="pre-shell, post-edit or stop")], review: ReviewOpt = True):
    """Codex hook: reads the hook JSON on stdin."""
    _answer(hooks.codex, event, review)


@hook_app.command("antigravity")
def hook_antigravity(event: Annotated[str, typer.Option(help="pre-shell, post-edit or stop")],
                     review: ReviewOpt = True):
    """Antigravity hook: reads the hook JSON on stdin."""
    _answer(hooks.antigravity, event, review)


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
        typer.echo(f"wutt couldn't describe this project: {e}")


def main() -> None:
    try:
        app()
    except Exception:
        traceback.print_exc()
        sys.exit(2)   # 1 would say that the docs have errors
