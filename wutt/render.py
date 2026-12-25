"""Write the docs as standard Markdown or HTML for any site generator (ADR 0013)."""

from __future__ import annotations

import html
import posixpath
import re
import shutil
from pathlib import Path

from .facts import Facts, Mention
from .files import docs_files
from .project import folders

MARK = ".wutt-render"   # marks a folder that wutt wrote, and so may replace
CODE = re.compile(r"(`[^`]+`)")
MARKUP = re.compile(r"[\\`*\[\]]|(?<![^\W_])_|_(?![^\W_])")   # an underscore inside a word, as in dma_queue, is text


def _title(facts: Facts, term_id: str) -> str:
    return facts.terms[term_id].summary


def _markdown(text: str) -> str:
    """The text of a glossary entry, written so that Markdown shows it as it is, with its `code` marked."""
    return "".join(part if i % 2 else MARKUP.sub(r"\\\g<0>", html.escape(part, quote=False))
                   for i, part in enumerate(CODE.split(text)))


def _href(facts: Facts, here: str, term_id: str, glossary: str) -> str:
    sites = facts.definitions.get(term_id)
    target = sites[0].page.doc_rel if sites else glossary
    rel = "" if target == here else posixpath.relpath(target, posixpath.dirname(here) or ".")
    return f"{rel}#term-{term_id}"


def _replacement(facts: Facts, m: Mention, source: str, glossary: str) -> str | None:
    link = m.link
    if link is None or min(link.src_start, link.src_end, link.text_start, link.text_end) < 0:
        return None
    text = source[link.text_start:link.text_end]
    title = html.escape(_title(facts, m.term))
    if m.kind == "def":
        return f'<dfn id="term-{m.term}" title="{title}">{text}</dfn>'
    if facts.config.term_style == "highlight":
        return f'<span class="term" title="{title}">{text}</span>'
    href = _href(facts, m.page.doc_rel, m.term, glossary)
    if m.block.html:
        return f'<a href="{html.escape(href)}" title="{title}">{text}</a>'
    md_title = _title(facts, m.term).replace("\\", "\\\\").replace('"', '\\"')
    return f'[{text}]({href} "{md_title}")'


def unsafe_target(facts: Facts, out: Path) -> str | None:
    """Why wutt won't replace the folder `out`, or None if it may. Replacing deletes what is there."""
    root, docs = facts.root.resolve(), (facts.root / facts.config.docs).resolve()
    if out == root or out in root.parents:
        return "it contains the project"
    if out == docs or out in docs.parents or docs in out.parents:
        return "it overlaps the docs folder"
    if out.is_file():
        return "it is a file"
    if out.is_dir() and any(out.iterdir()) and not (out / MARK).is_file():
        return "it isn't empty, and wutt didn't write it; delete it yourself or choose another folder"
    return None


def render(facts: Facts, out: Path) -> list[Path]:
    """Copy the docs folder to `out`, rewriting term markup, and add a generated glossary page."""
    docs = (facts.root / facts.config.docs).resolve()
    glossary_dir = folders(facts.root, facts.config)[1]
    html_only = bool(facts.pages) and all(pf.page.format == "html" for pf in facts.pages.values())
    glossary = "glossary.html" if html_only else "glossary.md"
    if glossary in facts.pages:
        glossary = "_" + glossary
    if problem := unsafe_target(facts, out):
        raise ValueError(f"{out}: {problem}")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / MARK).write_text("Written by `wutt render`, which replaces this folder on its next run.\n", encoding="utf-8")
    written = []
    for src in docs_files(docs):
        if glossary_dir in src.resolve().parents:
            continue
        doc_rel = src.relative_to(docs).as_posix()
        dest = out / doc_rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        pf = facts.pages.get(doc_rel)
        if pf is None:
            shutil.copy2(src, dest)
            continue
        source = pf.page.source
        edits = []
        for m in pf.mentions:
            if m.kind in ("def", "term", "fwd"):
                repl = _replacement(facts, m, source, glossary)
                if m.link and repl is not None:
                    edits.append((m.link.src_start, m.link.src_end, repl))
        for _, link in pf.unknown:  # leave the text, drop the broken term link
            if min(link.src_start, link.src_end, link.text_start, link.text_end) >= 0:
                edits.append((link.src_start, link.src_end, source[link.text_start:link.text_end]))
        seen = set()
        for s, e, repl in sorted(edits, reverse=True):
            if (s, e) not in seen:
                source = source[:s] + repl + source[e:]
                seen.add((s, e))
        dest.write_text(source, encoding="utf-8")
        written.append(dest)
    gpath = out / glossary
    gpath.write_text(glossary_page(facts, html_only), encoding="utf-8")
    written.append(gpath)
    return written


def glossary_page(facts: Facts, as_html: bool = False) -> str:
    rows = []
    for t in sorted(facts.terms.values(), key=lambda t: t.name.lower()):
        sites = facts.definitions.get(t.id)
        where = sites[0].page.doc_rel if sites else None
        rows.append((t, where))
    if as_html:
        items = []
        for t, where in rows:
            note = " (deprecated)" if t.deprecated else ""
            link = f' <a href="{html.escape(where)}#term-{t.id}">Defined in {html.escape(where)}</a>.' if where else ""
            items.append(f'<dt id="term-{t.id}">{html.escape(t.name)}{note}</dt>'
                         f"<dd>{html.escape(t.summary)}{link}</dd>")
        return ("<!doctype html>\n<html><head><meta charset=\"utf-8\"><title>Glossary</title></head><body>\n"
                "<h1>Glossary</h1>\n<dl>\n" + "\n".join(items) + "\n</dl>\n</body></html>\n")
    lines = ["# Glossary", "", "Every term, with its summary and where it is defined.", ""]
    for t, where in rows:
        note = " *(deprecated)*" if t.deprecated else ""
        lines += [f'<a id="term-{t.id}"></a>', "", f"**{_markdown(t.name)}**{note}: {_markdown(t.summary)}", ""]
        facts_line = []
        if where:
            facts_line.append(f"Defined in [{where}]({where}#term-{t.id}).")
        if t.replaced_by and t.replaced_by in facts.terms:
            facts_line.append(f"Use [{_markdown(facts.terms[t.replaced_by].name)}](#term-{t.replaced_by}) instead.")
        if facts_line:
            lines += [" ".join(facts_line), ""]
    return "\n".join(lines)
