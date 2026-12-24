"""Rule documentation, generated from the rule modules: `wutt rule` and the rules reference page."""

from __future__ import annotations

import inspect
import re

from . import rules as registry
from .config import Settings

OPTION = re.compile(r"^\s+(\w+):\s*[^=]+=\s*(.+?)(?:\s+#\s*(.*))?$")
FENCE = re.compile(r"^```(markdown|html|files)[ \t]+(fail|pass)(?:[ \t]+\d+)?[ \t]*$", re.MULTILINE)


def options(cls) -> list[tuple[str, str, str]]:
    """(option name, default, description), read from the rule's `Options` class."""
    if cls.Options is registry.RuleOptions:
        return []
    out = []
    for line in inspect.getsource(cls.Options).splitlines()[1:]:
        m = OPTION.match(line)
        if m:
            out.append((m.group(1).replace("_", "-"), m.group(2), m.group(3) or ""))
    return out


def _body(cls, heading_level: int) -> str:
    doc = cls.doc().split("\n", 1)[1].strip() if "\n" in cls.doc() else ""
    doc = re.sub(r"^## Why\s*\n", "", doc, flags=re.MULTILINE)
    doc = re.sub(r"^## Examples\s*$", "#" * heading_level + " Examples", doc, flags=re.MULTILINE)

    def fence(m: re.Match) -> str:
        label = "Reported:" if m.group(2) == "fail" else "Not reported:"
        lang = "text" if m.group(1) == "files" else m.group(1)
        return f"\n{label}\n\n```{lang}"
    doc = FENCE.sub(fence, doc)
    doc = re.sub(r"^(#+ Examples)\n+", r"\1\n\n", doc, flags=re.MULTILINE)
    return re.sub(r"^```\n(?=\S)", "```\n\n", doc, flags=re.MULTILINE)


def rule_text(cls, settings: Settings | None = None, doc_rel: str | None = None) -> str:
    fix = cls.fix or "none"
    since = f"   Since: {cls.since}" if cls.since else ""   # a project's own rule has none
    lines = [f"{cls.code} {cls.name}", "", cls.summary(), "",
             f"Default: {cls.default}   Fix: {fix}   Status: {cls.status}{since}"]
    if settings is not None:
        level, source = settings.explain(cls, doc_rel)
        lines.append(f"In this project: {level} ({source})")
    opts = options(cls)
    if opts:
        current = settings.options(cls) if settings is not None else cls.Options()
        lines += ["", "Options:"]
        for name, default, desc in opts:
            value = getattr(current, name.replace("-", "_"))
            lines.append(f"  {name} = {value!r}  (default {default}){'  ' + desc if desc else ''}")
    lines += ["", _body(cls, 2)]
    return "\n".join(lines).rstrip() + "\n"


def catalogue_table(settings: Settings | None = None) -> str:
    rows = [("Code", "Name", "Default", "Here", "Fix", "Status", "Summary")]
    for code, cls in sorted(registry.REGISTRY.items(), key=lambda kv: _order(kv[0])):
        here = settings.level(cls) if settings is not None else ""
        rows.append((code, cls.name, cls.default, here, cls.fix or "", cls.status, cls.summary()))
    widths = [max(len(r[i]) for r in rows) for i in range(6)]
    return "\n".join("  ".join(r[i].ljust(widths[i]) for i in range(6)) + "  " + r[6] for r in rows)


def _order(code: str) -> tuple:
    cats = list(registry.CATEGORIES)
    cat = registry.category(code)
    return (cats.index(cat) if cat in cats else len(cats), code)


def catalogue_markdown() -> str:
    out = ["# Rules", "",
           "Every rule wutt ships, generated from the rule modules by `wutt rule --all --format md`. Each rule "
           "has a code, a name, a default level and, for some, a fix and options. The examples are the rule's "
           "tests: wutt's test suite runs every one of them.", ""]
    by_cat: dict[str, list] = {}
    for _, cls in sorted(registry.REGISTRY.items(), key=lambda kv: _order(kv[0])):
        by_cat.setdefault(cls.category(), []).append(cls)
    for cat, classes in by_cat.items():
        out += [f"## {registry.CATEGORIES.get(cat, cat)} ({cat})", "",
                "| Code | Name | Default | Fix | Summary |", "|---|---|---|---|---|"]
        out += [f"| [{c.code}](#{c.code.lower()}-{c.name}) | {c.name} | {c.default} | {c.fix or '—'} | "
                f"{c.summary()} |" for c in classes]
        out.append("")
        for c in classes:
            status = ", preview" if c.status == "preview" else ""
            out += [f"### {c.code} {c.name}", "", c.summary(), "",
                    f"Default: `{c.default}`. Fix: {c.fix or 'none'}{status}.", ""]
            opts = options(c)
            if opts:
                out += ["| Option | Default | Meaning |", "|---|---|---|"]
                out += [f"| `{n}` | `{d}` | {desc} |" for n, d, desc in opts]
                out.append("")
            out += [_body(c, 4), ""]
    return "\n".join(out).rstrip() + "\n"
