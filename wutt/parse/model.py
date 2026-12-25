"""The page model that both parsers produce: blocks of visible text mapped back to the source."""

from __future__ import annotations

import bisect
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from ..diagnostics import closest
from ..glossary import GAP

TAGGED = ("def", "term", "fwd")
_QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"'})
_COLLAPSIBLE = re.compile(r"[^\S ]|  ")   # whitespace that isn't a single space
MARKER = re.compile(r"<!--\s*wutt:\s*(ignore-start|ignore-end|ignore)\b(.*?)-->", re.DOTALL)


@dataclass
class Link:
    kind: str                 # "def", "term", "fwd", or "href" for any other link
    target: str               # the term ID, or the raw href
    start: int                # link text span in Block.text
    end: int = -1
    src_start: int = -1       # source span of the whole link
    src_end: int = -1
    text_start: int = -1      # source span of the link text
    text_end: int = -1
    id_start: int = -1        # source span of "kind:ID" (Markdown, HTML href) or of the ID (HTML data-term)
    id_end: int = -1


@dataclass
class Block:
    """A paragraph, list item, table cell or heading."""

    text: str                 # visible text, whitespace collapsed, quotes straightened
    offsets: list[int]        # source offset of each character of `text`, -1 if synthetic
    line: int                 # 1-based first and last source line
    end_line: int
    heading: int              # heading level, or 0
    links: list[Link] = field(default_factory=list)
    tagged: list[bool] = field(default_factory=list)    # inside a def/term/fwd link's text
    in_link: list[bool] = field(default_factory=list)   # inside an ordinary link's text
    code: list[bool] = field(default_factory=list)      # inline code
    html: bool = False                                  # written in HTML, also when it is in a Markdown page
    _views: dict = field(default_factory=dict, repr=False)

    def view(self, code: Any = False, keep_tagged: bool = False) -> str:
        """The text that a form with this `code` setting may see; everything else becomes GAP."""
        key = (code, keep_tagged)
        if key not in self._views:
            has_tagged, has_code = any(self.tagged), any(self.code)
            if code == "only" and not has_code:
                view = GAP * len(self.text)
            elif (code is True or not has_code) and (keep_tagged or not has_tagged):
                view = self.text
            else:
                hide_tagged = not keep_tagged
                view = "".join(
                    GAP if (t and hide_tagged) or (k if code is False else (code == "only" and not k)) else c
                    for c, t, k in zip(self.text, self.tagged, self.code, strict=True))
            self._views[key] = view
        return self._views[key]

    def views(self, keep_tagged: bool = False):
        return lambda code: self.view(code, keep_tagged)

    def words(self) -> int:
        return len(re.findall(r"\w+", self.text.replace(GAP, " ")))

    def source_span(self, start: int, end: int) -> tuple[int, int]:
        """Source offsets of text[start:end], or (-1, -1) if they aren't known."""
        known = [o for o in self.offsets[start:end] if o >= 0]
        if not known or self.offsets[start] < 0 or self.offsets[end - 1] < 0:
            return -1, -1
        return self.offsets[start], self.offsets[end - 1] + 1


@dataclass
class Marker:
    """An ignore marker (ADR 0010)."""

    directive: str            # "ignore", "ignore-start" or "ignore-end"
    selectors: list[str]
    phrases: list[str]
    comment: str
    line: int
    end_line: int
    src_start: int
    src_end: int
    whole_lines: bool         # alone on its lines
    block: Block | None = None             # set for a marker inside a block
    next_lines: tuple[int, int] | None = None  # the block-level element after the marker

    @property
    def blanket(self) -> bool:
        return not self.selectors and not self.phrases


@dataclass
class Page:
    path: Path
    rel: str                  # relative to the project root, used in diagnostics
    format: str               # "md" or "html"
    source: str
    line_starts: list[int]
    blocks: list[Block]
    markers: list[Marker]
    requires: list[str] = field(default_factory=list)
    requires_line: int = 1
    ignore: list[str] = field(default_factory=list)
    ignore_line: int = 1
    settings_problems: list[tuple[int, str, list[str]]] = field(default_factory=list)  # (line, message, ways)
    references: list[Link] = field(default_factory=list)   # targets given apart from the text: "[t]: term:tiler"

    def position(self, offset: int) -> tuple[int, int]:
        return position(self.line_starts, offset)


def position(line_starts: list[int], offset: int) -> tuple[int, int]:
    """The line and the column of an offset, both from 1."""
    if offset < 0:
        return 1, 1
    i = bisect.bisect_right(line_starts, offset) - 1
    return i + 1, offset - line_starts[i] + 1


def line_starts(source: str) -> list[int]:
    out, pos = [], 0
    for ln in source.split("\n"):
        out.append(pos)
        pos += len(ln) + 1
    return out


PAGE_SETTINGS = ("requires", "ignore")


def unknown_setting(spelled: str, prefix: str = "") -> tuple[str, list[str]]:
    """The message and ways out for a page setting wutt doesn't know; HTML names them `wutt-...`."""
    close = closest(spelled.removeprefix(prefix), PAGE_SETTINGS)
    ways = [f"did you mean {prefix}{close}?"] if close else [f"use {' or '.join(prefix + k for k in PAGE_SETTINGS)}"]
    return f"'{spelled}' is not a {'wutt meta tag' if prefix else 'page setting'}, so wutt ignores it.", ways


def classify(href: str) -> tuple[str, str]:
    scheme, sep, rest = href.partition(":")
    if sep and scheme in TAGGED:
        return scheme, rest
    return "href", href


def parse_marker(match: re.Match, src_start: int, source: str, starts: list[int]) -> Marker:
    directive, body = match.group(1), match.group(2).strip()
    body = body.replace("“", '"').replace("”", '"')   # an editor's smart quotes still quote a phrase
    comment = ""
    if body.startswith("--"):
        body, comment = "", body[2:].strip()
    elif " -- " in body:
        body, comment = body.split(" -- ", 1)
    phrases = [p.strip() for p in re.findall(r'"([^"]*)"', body) if p.strip()]
    selectors = [s for s in re.split(r"[,\s]+", re.sub(r'"[^"]*"', " ", body)) if s]
    src_end = src_start + len(match.group(0))
    line = bisect.bisect_right(starts, src_start)
    end_line = bisect.bisect_right(starts, max(src_start, src_end - 1))
    ls, le = starts[line - 1], source.find("\n", src_end)
    le = len(source) if le < 0 else le
    whole = not source[ls:src_start].strip() and not source[src_end:le].strip()
    return Marker(directive, selectors, phrases, comment.strip(), line, end_line, src_start, src_end, whole)


class TextBuilder:
    """Accumulates the visible text of one block, with a source offset and masks per character."""

    def __init__(self) -> None:
        self.chars: list[str] = []
        self.offsets: list[int] = []
        self.tagged: list[bool] = []
        self.in_link: list[bool] = []
        self.code: list[bool] = []
        self.links: list[Link] = []
        self.open: Link | None = None

    def emit(self, s: str, positions, code: bool = False) -> None:
        tagged = self.open is not None and self.open.kind in TAGGED
        in_link = self.open is not None and self.open.kind == "href"
        chars, offsets = self.chars, self.offsets
        start = len(chars)
        last = chars[-1] if chars else " "
        s = s.translate(_QUOTES)
        if len(s) == len(positions) and not _COLLAPSIBLE.search(last + s):
            chars += s
            offsets += positions
        else:
            for ch, p in zip(s, positions, strict=False):
                if ch.isspace():
                    if last == " ":
                        continue
                    ch = " "
                chars.append(ch)
                offsets.append(p)
                last = ch
        n = len(chars) - start
        self.tagged += [tagged] * n
        self.in_link += [in_link] * n
        self.code += [code] * n

    def gap(self) -> None:
        self._push(GAP, -1, False)

    def _push(self, ch: str, p: int, code: bool) -> None:
        self.chars.append(ch)
        self.offsets.append(p)
        self.tagged.append(self.open is not None and self.open.kind in TAGGED)
        self.in_link.append(self.open is not None and self.open.kind == "href")
        self.code.append(code)

    def open_link(self, link: Link) -> None:
        link.start = len(self.chars)
        self.open = link

    def close_link(self) -> Link | None:
        link, self.open = self.open, None
        if link is not None:
            link.end = len(self.chars)
            self.links.append(link)
        return link

    @property
    def empty(self) -> bool:
        return not any(c not in (" ", GAP) for c in self.chars)

    def build(self, line: int, end_line: int, heading: int) -> Block:
        while self.chars and self.chars[-1] == " ":
            for a in (self.chars, self.offsets, self.tagged, self.in_link, self.code):
                a.pop()
        return Block("".join(self.chars), self.offsets, line, end_line, heading, self.links,
                     self.tagged, self.in_link, self.code)
