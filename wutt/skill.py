"""The agent skill (ADR 0012): fixed conventions, and a project section that wutt prints when the skill loads."""

from __future__ import annotations

import shutil
import sys
from collections import Counter
from importlib.resources import files
from pathlib import Path

from . import __version__
from . import rules as registry
from .config import Settings
from .diagnostics import ERROR, WARN, plural
from .engine import run
from .facts import Facts, load
from .glossary import Term
from .ruledocs import _order

FOLDERS = {"claude": ".claude/skills",   # where each agent looks, from the project
           "codex": ".agents/skills", "antigravity": ".agents/skills"}
SUMMARY_LIMIT = 100   # above this many terms, the term list leaves out summaries, forms and definition sites


def default_command(root: Path) -> str:
    """How an agent in this project runs wutt: by path if wutt is installed inside the project, else by name."""
    here = shutil.which("wutt", path=str(Path(sys.executable).parent))
    root = root.resolve()
    return Path(here).relative_to(root).as_posix() if here and Path(here).is_relative_to(root) else "wutt"


def render(facts: Facts, command: str = "wutt") -> str:
    cfg = facts.config
    text = files("wutt").joinpath("skill.md").read_text(encoding="utf-8")
    for key, value in (("wutt", command), ("version", __version__), ("docs", cfg.docs.rstrip("/")),
                       ("glossary", (cfg.glossary or f"{cfg.docs}/glossary").rstrip("/"))):
        text = text.replace("{{" + key + "}}", value)
    return text


def install(facts: Facts, folder: Path, command: str = "wutt") -> Path:
    path = folder / "wutt" / "SKILL.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(facts, command), encoding="utf-8")
    return path


def installed(root: Path) -> list[Path]:
    """The skill folders of this project that have a copy, or the one for Claude Code if none has."""
    folders = [root / f for f in dict.fromkeys(FOLDERS.values())]
    return [f for f in folders if (f / "wutt" / "SKILL.md").is_file()] or [root / FOLDERS["claude"]]


def context(config_path: Path | None = None, skill_version: str | None = None) -> str:
    """The project section: what the docs look like now, which rules are mandatory, and every term."""
    out = []
    if skill_version and skill_version != __version__:
        out += [(f"This skill was written by wutt {skill_version}, and wutt {__version__} is installed. Tell the "
                 "user that `wutt skill install` updates the skill, and `wutt init --agent` with `claude`, `codex` or "
                 "`antigravity` updates the hooks."), ""]
    facts = load(config_path)
    settings = Settings(facts.config, facts.config_path, facts.config_lines)
    cfg = facts.config
    formats = Counter(pf.page.format for pf in facts.pages.values())
    kinds = ", ".join(f"{n} {'Markdown' if f == 'md' else 'HTML'}" for f, n in sorted(formats.items()))
    glossary = (cfg.glossary or f"{cfg.docs}/glossary").rstrip("/")
    out.append(f"wutt {__version__} reads {plural(len(facts.pages), 'page')} in {cfg.docs.rstrip('/')}/ ({kinds}) "
               f"and {plural(len(facts.terms), 'term')} in {glossary}/.")

    counts = Counter(d.level for d in run(facts, settings).diagnostics)
    out.append(f"Right now the docs have {plural(counts[ERROR], 'error')} and {plural(counts[WARN], 'warning')}; "
               "`wutt check` lists them.")
    if counts[ERROR]:
        out.append("The stop hook blocks on every error, including errors that were there before you started.")

    levels: dict[str, list[str]] = {ERROR: [], WARN: []}
    for code, cls in sorted(registry.REGISTRY.items(), key=lambda kv: _order(kv[0])):
        level = settings.level(cls)
        if level in levels:
            levels[level].append(f"{code} {cls.name}")
    out += ["", "Mandatory rules, reported as errors: " + (", ".join(levels[ERROR]) or "none") + ".",
            "Reminders, reported as warnings: " + (", ".join(levels[WARN]) or "none") + "."]
    if cfg.per_file_rules:
        out.append("Some pages have their own settings; `wutt config show PAGE` shows them.")
    if cfg.term_style == "highlight":
        out.append("This project renders term links as highlights, so a term link doesn't introduce a term: "
                   "define the term, or require the page that defines it.")

    brief = len(facts.terms) > SUMMARY_LIMIT
    out += ["", "Terms, with the names to avoid after \"Not\":" if not brief else
            f"Terms, with the names to avoid after \"Not\". There are {len(facts.terms)}, so summaries are left out; "
            "`wutt term show` prints one:"]
    out += [_term(facts, t, brief) for t in sorted(facts.terms.values(), key=lambda t: t.name.lower())]
    return "\n".join(out)


def _term(facts: Facts, t: Term, brief: bool) -> str:
    def show(forms):  # the name is a form too, sometimes repeated in `forms` to set its options
        return ", ".join(dict.fromkeys(f.source if f.literal is not None else f"/{f.source}/" for f in forms
                                       if f.literal is None or f.literal.lower() != t.name.lower()))

    parts = [f"- {t.name} (`{t.id}`)" + ("" if brief else f": {t.summary.rstrip('.')}.")]
    if not brief and show(t.forms):
        parts.append(f"Also: {show(t.forms)}.")
    if show(t.rejects):
        parts.append(f"Not: {show(t.rejects)}.")
    if t.entry.deprecated:
        dep = t.entry.deprecated
        parts.append(f"Deprecated; use `{dep}` instead." if isinstance(dep, str) else "Deprecated.")
    if not brief:
        sites = facts.definitions.get(t.id)
        parts.append(f"Defined in {sites[0].page.rel}." if sites else "Not defined on any page yet.")
    return " ".join(parts)
