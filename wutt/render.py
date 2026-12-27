"""Write the docs as standard Markdown or HTML for any site generator (ADR 0013)."""

from __future__ import annotations

import html
import posixpath
import shutil
from pathlib import Path

from .diagnostics import Edit, replace_spans
from .facts import Facts, Mention, PageFacts
from .files import docs_files
from .glossary_page import anchor, html_page, markdown_page
from .markup import address, unwrap_edit
from .parse import TAGGED, Link
from .project import folders, leads_out

MARK = ".wutt-render"   # marks a folder that wutt wrote, and so may replace


def _href(facts: Facts, here: str, term_id: str, glossary: str) -> str:
    sites = facts.definitions.get(term_id)
    target = sites[0].page.doc_rel if sites else glossary
    rel = "" if target == here else posixpath.relpath(target, posixpath.dirname(here) or ".")
    return f"{address(rel)}#{anchor(term_id)}"


def _link_edit(facts: Facts, m: Mention, link: Link, glossary: str) -> Edit:
    """Replace the markup of a term with what a browser understands."""
    text = m.page.page.source[link.text_start:link.text_end]
    summary = facts.terms[m.term].summary
    title = html.escape(summary)
    if m.kind == "def":
        new = f'<dfn id="{anchor(m.term)}" title="{title}">{text}</dfn>'
    elif facts.config.term_style == "highlight":
        new = f'<span class="term" title="{title}">{text}</span>'
    else:
        href = _href(facts, m.page.doc_rel, m.term, glossary)
        if m.block.html:
            new = f'<a href="{html.escape(href)}" title="{title}">{text}</a>'
        else:
            quoted = summary.replace("\\", "\\\\").replace('"', '\\"')
            new = f'[{text}]({href} "{quoted}")'
    return Edit(link.src_start, link.src_end, new)


def unsafe_target(facts: Facts, out: Path) -> str | None:
    """Why wutt won't replace the folder `out`, or None if it may. Replacing deletes what is there."""
    root, docs = facts.root.resolve(), facts.docs
    if out == root or out in root.parents:
        return "it contains the project"
    if out == docs or out in docs.parents or docs in out.parents:
        return "it overlaps the docs folder"
    if out.is_file():
        return "it is a file"
    if out.is_dir() and any(out.iterdir()) and not (out / MARK).is_file():
        return "it isn't empty, and wutt didn't write it; delete it yourself or choose another folder"
    return None


def from_elsewhere(facts: Facts) -> list[str]:
    """The files that wutt would publish although they aren't in the project, or the docs folder if it isn't either.

    One of them may hold a secret.
    """
    docs, term_entries = folders(facts.root, facts.config)
    name = facts.config.docs_folder
    if leads_out(facts.root / name, facts.root, facts.config):
        return [name]
    links = (posixpath.join(name, p.relative_to(docs).as_posix()) for p in docs_files(docs)
             if p.is_symlink() and term_entries not in p.parents)
    return [rel for rel in links if leads_out(facts.root / rel, facts.root, facts.config)]


def render(facts: Facts, out: Path) -> list[Path]:
    """Copy the docs folder to `out`, rewriting term markup, and add a generated glossary page."""
    if problem := unsafe_target(facts, out) or ", ".join(from_elsewhere(facts)):
        raise ValueError(f"{out}: {problem}")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    (out / MARK).write_text("Written by `wutt render`, which replaces this folder on its next run.\n", encoding="utf-8")
    html_only = bool(facts.pages) and all(pf.page.format == "html" for pf in facts.pages.values())
    glossary = _glossary_name(facts, html_only)
    written = _write_pages(facts, out, glossary)
    homes = {term_id: sites[0].page.doc_rel for term_id, sites in facts.definitions.items()}
    page = html_page if html_only else markdown_page
    (out / glossary).write_text(page(facts.terms, homes), encoding="utf-8")
    return [*written, out / glossary]


def _glossary_name(facts: Facts, html_only: bool) -> str:
    """A name for the generated page that no file in the docs has, whether it is a page or not."""
    name = "glossary.html" if html_only else "glossary.md"
    while (facts.docs / name).exists():
        name = "_" + name
    return name


def _write_pages(facts: Facts, out: Path, glossary: str) -> list[Path]:
    """Write every page with its links rewritten, and copy the other files. Returns the pages."""
    docs, term_entries = folders(facts.root, facts.config)
    written = []
    for src in docs_files(docs):
        if term_entries in src.resolve().parents:
            continue
        doc_rel = src.relative_to(docs).as_posix()
        dest = out / doc_rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        if doc_rel in facts.pages:
            dest.write_text(_rendered(facts, facts.pages[doc_rel], glossary), encoding="utf-8")
            written.append(dest)
        else:
            shutil.copy2(src, dest)
    return written


def _rendered(facts: Facts, pf: PageFacts, glossary: str) -> str:
    source = pf.page.source
    edits = [_link_edit(facts, m, m.link, glossary) for m in pf.mentions
             if m.kind in TAGGED and m.link and m.link.located]
    edits += [edit for site in pf.unknown_terms if (edit := unwrap_edit(source, site.link))]
    return replace_spans(source, edits)
