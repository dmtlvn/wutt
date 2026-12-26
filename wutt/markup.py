"""How a term link is written, in Markdown and in HTML (ADR 0004), and the edits that add or remove one."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING
from urllib.parse import quote

from .diagnostics import Edit

if TYPE_CHECKING:
    from .facts import Mention
    from .parse import Link, TermLinkKind


def term_link(text: str, kind: TermLinkKind, term_id: str, html: bool) -> str:
    """A link of this kind around a text that is already in the syntax of the page."""
    if not html:
        return f"[{text}]({kind}:{term_id})"
    return f'<dfn data-term="{term_id}">{text}</dfn>' if kind == "def" else page_link(text, f"{kind}:{term_id}", html)


def page_link(text: str, href: str, html: bool) -> str:
    return f'<a href="{href}">{text}</a>' if html else f"[{text}]({href})"


def address(path: str) -> str:
    """The path of a page as a link needs it, in Markdown and in HTML: `my%20page.md`. Letters stay as they are."""
    return re.sub(r"[^\w/.~-]", lambda m: quote(m[0]), path)


def unwrap_edit(source: str, link: Link | None) -> Edit | None:
    """Replace a link with its own text."""
    if link is None or not link.located:
        return None
    return Edit(link.src_start, link.src_end, source[link.text_start:link.text_end])


def wrap_edit(m: Mention) -> Edit | None:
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
    return Edit(s, e, term_link(src, "term", m.term, m.block.html))


def _code_span(m: Mention, source: str, s: int, e: int) -> tuple[int, int] | None:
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
