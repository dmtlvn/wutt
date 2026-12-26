"""The generated glossary page: every term with its summary, in Markdown or as an HTML list (ADR 0013 and 0017)."""

from __future__ import annotations

import html
import re
from collections.abc import Callable

from .glossary import Term, by_name
from .markup import address

CODE = re.compile(r"(`[^`]+`)")
MARKUP = re.compile(r"[\\`*\[\]]|(?<![^\W_])_|_(?![^\W_])")   # an underscore inside a word, as in dma_queue, is text


def anchor(term_id: str) -> str:
    return f"term-{term_id}"


def markdown_page(terms: dict[str, Term], homes: dict[str, str]) -> str:
    """The page for a Markdown site. `homes` has the page that defines each term, if one does."""
    lines = ["# Glossary", "", "Every term, with its summary and where it is defined.", ""]
    for t in by_name(terms.values()):
        note = " *(deprecated)*" if t.deprecated else ""
        lines += [f'<a id="{anchor(t.id)}"></a>', "", f"**{_markdown(t.name)}**{note}: {_markdown(t.summary)}", ""]
        about = []
        if home := homes.get(t.id):
            about.append(f"Defined in [{_markdown(home)}]({address(home)}#{anchor(t.id)}).")
        if new := _replacement(terms, t):
            about.append(f"Use [{_markdown(new.name)}](#{anchor(new.id)}) instead.")
        if about:
            lines += [" ".join(about), ""]
    return "\n".join(lines)


def html_page(terms: dict[str, Term], homes: dict[str, str]) -> str:
    """The page for a site written in HTML only."""
    def defined_in(t: Term) -> str:
        home = homes.get(t.id, "")
        return f' <a href="{address(home)}#{anchor(t.id)}">Defined in {html.escape(home)}</a>.' if home else ""

    entries = html_entries(terms, lambda term_id: f"#{anchor(term_id)}", after=defined_in)
    return ('<!doctype html>\n<html><head><meta charset="utf-8"><title>Glossary</title></head><body>\n'
            "<h1>Glossary</h1>\n<dl>\n" + "\n".join(entries) + "\n</dl>\n</body></html>\n")


def html_entries(terms: dict[str, Term], href: Callable[[str], str], link_names: bool = False,
                 after: Callable[[Term], str] = lambda t: "") -> list[str]:
    """The entries of an HTML definition list. `href` gives the address of a term, and `after` ends its entry."""
    out = []
    for t in by_name(terms.values()):
        name = f'<a href="{href(t.id)}">{_html(t.name)}</a>' if link_names else _html(t.name)
        note = " <em>(deprecated)</em>" if t.deprecated else ""
        new = _replacement(terms, t)
        instead = f' Use <a href="{href(new.id)}">{_html(new.name)}</a> instead.' if new else ""
        out += [f'<dt id="{anchor(t.id)}">{name}{note}</dt>', f"<dd>{_html(t.summary)}{instead}{after(t)}</dd>"]
    return out


def _replacement(terms: dict[str, Term], t: Term) -> Term | None:
    return terms.get(t.replaced_by) if t.replaced_by else None


def _markdown(text: str) -> str:
    """The text of a term entry, written so that Markdown shows it as it is, with its `code` marked."""
    return "".join(part if i % 2 else MARKUP.sub(r"\\\g<0>", html.escape(part, quote=False))
                   for i, part in enumerate(CODE.split(text)))


def _html(text: str) -> str:
    """The text of a term entry as HTML, with its `code` marked."""
    return re.sub(r"`([^`]+)`", r"<code>\1</code>", html.escape(text, quote=False))
