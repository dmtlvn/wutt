"""HTML pages, parsed with the standard library's html.parser.

html.parser reports the source position of every tag, text run and entity, which lxml doesn't,
and fixes need exact offsets. This module turns its events into the same blocks as Markdown.
"""

from __future__ import annotations

import bisect
import html
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

from .. import files
from .model import (
    MARKER,
    Block,
    Link,
    LinkKind,
    Marker,
    Page,
    SettingsProblem,
    TextBuilder,
    classify,
    line_starts,
    parse_marker,
    unknown_setting,
)

BOUNDARY = {"p", "li", "td", "th", "dt", "dd", "figcaption", "caption", "blockquote", "div", "section",
            "article", "main", "header", "footer", "nav", "aside", "body", "html", "ul", "ol", "dl", "table",
            "tr", "thead", "tbody", "tfoot", "figure", "details", "summary", "h1", "h2", "h3", "h4", "h5", "h6"}
SKIP = {"script", "style", "pre", "template", "head", "title", "svg", "math", "noscript", "textarea"}
CODE = {"code", "kbd", "samp", "var", "tt"}
AUTO_CLOSE = {"p", "li", "dt", "dd", "td", "th", "tr"}


@dataclass(eq=False)
class _MarkedElement:
    """An open element that comes right after ignore markers, which therefore cover it."""
    tag: str
    depth: int
    line: int
    markers: list[Marker]


class _Parser(HTMLParser):
    def __init__(self, source: str, starts: list[int] | None = None):
        super().__init__(convert_charrefs=False)
        self.src = source
        self.starts = line_starts(source) if starts is None else starts
        self.blocks: list[Block] = []
        self.markers: list[Marker] = []
        self.requires: list[str] = []
        self.requires_line = 1
        self.ignore: list[str] = []
        self.ignore_line = 1
        self.problems: list[SettingsProblem] = []
        self.stack: list[str] = []        # open boundary elements
        self.skip: list[str] = []         # open skipped elements
        self.code = 0
        self.tb = TextBuilder()
        self.inline: list[Marker] = []    # markers inside the current text run
        self.pending: list[Marker] = []   # markers waiting for their next element
        self.marked: list[_MarkedElement] = []
        self.link_tag = ""                # the element that opened the current link

    # -- positions --------------------------------------------------------------

    def _abs(self) -> int:
        line, col = self.getpos()
        return self.starts[line - 1] + col

    def _line(self) -> int:
        return self.getpos()[0]

    # -- blocks -----------------------------------------------------------------

    def _heading(self) -> int:
        top = self.stack[-1] if self.stack else ""
        return int(top[1]) if re.fullmatch(r"h[1-6]", top) else 0

    def _flush(self) -> None:
        tb = self.tb
        if tb.open is not None:  # a link left open across a block boundary
            tb.close_link()
        if not tb.empty:
            known = [o for o in tb.offsets if o >= 0]
            first = self._pos_line(known[0]) if known else self._line()
            last = self._pos_line(known[-1]) if known else first
            block = tb.build(first, last, self._heading())
            block.html = True
            self.blocks.append(block)
            for m in self.inline:
                m.block = block
            if self.pending:
                for m in self.pending:
                    m.next_lines = (first, last)
                self.pending = []
        self.tb = TextBuilder()
        self.inline = []

    def _pos_line(self, offset: int) -> int:
        return bisect.bisect_right(self.starts, offset)

    def _start_marked(self, tag: str) -> None:
        if self.pending:
            self.marked.append(_MarkedElement(tag, len(self.stack) + len(self.skip), self._line(), self.pending))
            self.pending = []

    def _end_marked(self, tag: str) -> None:
        depth = len(self.stack) + len(self.skip)
        element = next((e for e in reversed(self.marked) if e.tag == tag and e.depth >= depth), None)
        if element is not None:
            for m in element.markers:
                m.next_lines = (element.line, self._line())
            self.marked.remove(element)

    # -- events -----------------------------------------------------------------

    def handle_starttag(self, tag: str, attrs) -> None:
        attributes = {name: value or "" for name, value in attrs}
        if tag == "meta":
            self._read_setting(attributes.get("name", ""), attributes.get("content", ""))
        elif tag in SKIP:
            self._start_skipped(tag)
        elif self.skip:
            return
        elif tag in BOUNDARY:
            self._start_boundary(tag)
        elif tag in CODE:
            self.code += 1
        elif tag == "a":
            self._start_link(tag, *classify(attributes.get("href", "")))
        elif tag == "dfn" and "data-term" in attributes:
            self._start_link(tag, "def", attributes["data-term"])
        elif tag == "img":
            self.tb.gap()
        elif tag == "br":
            self.tb.emit(" ", [-1])

    def _read_setting(self, name: str, content: str) -> None:
        values = [value for value in re.split(r"[,\s]+", content) if value]
        if name == "wutt-requires":
            self.requires += values
            self.requires_line = self._line()
        elif name == "wutt-ignore":
            self.ignore += values
            self.ignore_line = self._line()
        elif name.startswith("wutt-"):
            self.problems.append(unknown_setting(self._line(), name, "wutt-"))

    def _start_skipped(self, tag: str) -> None:
        if not self.skip:
            self._flush()
            if tag == "pre":
                self._start_marked(tag)
        self.skip.append(tag)

    def _start_boundary(self, tag: str) -> None:
        self._flush()
        if tag in AUTO_CLOSE and self.stack and self.stack[-1] == tag:
            self.stack.pop()
        self._start_marked(tag)
        self.stack.append(tag)

    def _start_link(self, tag: str, kind: LinkKind, target: str) -> None:
        start, text = self._abs(), self.get_starttag_text() or ""
        link = Link(kind, target, 0, src_start=start, text_start=start + len(text))
        if kind != "href":
            written = target if tag == "dfn" else f"{kind}:{target}"
            at = text.find(written)
            if at >= 0:
                link.id_start, link.id_end = start + at, start + at + len(written)
        if self.tb.open is not None:
            self.tb.close_link()
        self.tb.open_link(link)
        self.link_tag = tag

    def handle_startendtag(self, tag: str, attrs) -> None:
        self.handle_starttag(tag, attrs)
        if tag not in ("meta", "img", "br") and tag not in SKIP:
            self.handle_endtag(tag)

    def handle_endtag(self, tag: str) -> None:
        if self.skip:
            if tag == self.skip[-1]:
                self.skip.pop()
                if not self.skip and tag == "pre":
                    self._end_marked(tag)
            return
        if tag in BOUNDARY:
            self._flush()
            if tag in self.stack:
                while self.stack:
                    if self.stack.pop() == tag:
                        break
            self._end_marked(tag)
        elif tag in CODE:
            self.code = max(0, self.code - 1)
        elif self.tb.open is not None and tag == self.link_tag:
            start = self._abs()
            end = self.src.find(">", start)
            link = self.tb.open
            link.text_end = start
            link.src_end = end + 1 if end >= 0 else start
            self.tb.close_link()

    def handle_data(self, data: str) -> None:
        if self.skip:
            return
        base = self._abs()
        self.tb.emit(data, range(base, base + len(data)), code=self.code > 0)

    def handle_entityref(self, name: str) -> None:
        self._entity(f"&{name};")

    def handle_charref(self, name: str) -> None:
        self._entity(f"&#{name};")

    def _entity(self, raw: str) -> None:
        if not self.skip:
            self.tb.emit(html.unescape(raw), [self._abs()], code=self.code > 0)

    def handle_comment(self, data: str) -> None:
        if self.skip:
            return
        full = f"<!--{data}-->"
        m = MARKER.match(full)
        if not m:
            return
        marker = parse_marker(m, self._abs(), self.src, self.starts)
        self.markers.append(marker)
        if not self.tb.empty:
            self.inline.append(marker)
            self.tb.gap()
        else:
            self.pending.append(marker)

    def close(self) -> None:
        super().close()
        self._flush()


def parse_fragment(source: str, starts: list[int], first: int, lines: list[str]) -> tuple[
        list[Block], list[Marker], list[Marker]]:
    """Read the HTML in some lines of a Markdown page, the first of which is number `first`, from 1.

    The lines have to be as long as they are on the page. Also returns the markers that still wait for the
    element after them.
    """
    p = _Parser(source, starts)
    p.lineno = first
    p.feed("\n".join(lines) + "\n")
    p.close()
    return p.blocks, p.markers, p.pending


def parse_html(path: Path, rel: str) -> Page:
    source = files.read(path)
    p = _Parser(source)
    p.feed(source)
    p.close()
    return Page(path, rel, "html", source, p.starts, p.blocks, p.markers,
                requires=p.requires, requires_line=p.requires_line, ignore=p.ignore,
                ignore_line=p.ignore_line, settings_problems=p.problems)
