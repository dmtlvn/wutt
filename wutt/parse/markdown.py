"""Markdown pages, parsed with markdown-it-py.

markdown-it-py gives line ranges for blocks but no positions for inline tokens, so each inline
token's children are aligned against the block's raw source to recover columns.
"""

from __future__ import annotations

import re
from itertools import zip_longest
from pathlib import Path

from markdown_it import MarkdownIt
from mdit_py_plugins.front_matter import front_matter_plugin
from ruamel.yaml import YAML

from .. import files
from ..diagnostics import yaml_problem
from .containers import containers_plugin
from .html import parse_fragment
from .model import (
    MARKER,
    PAGE_SETTINGS,
    TAGGED,
    Link,
    Marker,
    Page,
    TextBuilder,
    classify,
    line_starts,
    parse_marker,
    unknown_setting,
)

_MARKUP = set("*_~ \t\n\\")
_md = MarkdownIt("commonmark").enable("table").use(front_matter_plugin).use(containers_plugin)


class _BlockBuilder:
    def __init__(self, tok, heading: int, src_lines: list[str], starts: list[int], used: dict[int, int]):
        self.content = tok.content
        self.c2a = self._content_offsets(tok.map[0], src_lines, starts, used)
        self.line, self.end_line, self.heading = tok.map[0] + 1, tok.map[1], heading
        self.tb = TextBuilder()
        self.cur = 0
        self.inline_markers: list[tuple] = []

    def _content_offsets(self, first: int, src_lines, starts, used) -> list[int]:
        """Source offset of every character of the inline token's raw content."""
        out: list[int] = []
        for k, cl in enumerate(self.content.split("\n")):
            ln = first + k
            if ln >= len(src_lines):
                out += [-1] * (len(cl) + 1)
                continue
            s = src_lines[ln]
            start = used.get(ln, 0)
            idx = s.find(cl, start) if cl else start
            if idx < 0:
                idx = start
            used[ln] = idx + len(cl)
            base = starts[ln] + idx
            out += list(range(base, base + len(cl)))
            out.append(starts[ln] + len(s))  # the newline
        return out[:len(self.content)]

    def _abs(self, p: int) -> int:
        return self.c2a[p] if 0 <= p < len(self.c2a) else -1

    def _align(self, s: str, lo: int | None = None) -> list[int]:
        lo = self.cur if lo is None else lo
        idx = self.content.find(s, lo)
        if idx >= 0 and set(self.content[lo:idx]) <= _MARKUP:
            return list(range(idx, idx + len(s)))
        pos, j = [], lo  # escapes or entities: align character by character
        for ch in s:
            k = self.content.find(ch, j, j + 16)
            pos.append(k)
            if k >= 0:
                j = k + 1
        return pos

    def _emit(self, s: str, positions: list[int], code: bool = False) -> None:
        self.tb.emit(s, [self._abs(p) if p >= 0 else -1 for p in positions], code)

    def _close_paren(self, i: int) -> int:
        depth, j = 0, i
        while j < len(self.content):
            c = self.content[j]
            if c == "\\":
                j += 2
                continue
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
                if depth == 0:
                    return j
            j += 1
        return len(self.content) - 1

    def _code_span(self, bt: int) -> tuple[int, int]:
        """The content start and the end of the code span whose opening backticks start at `bt`."""
        c = self.content
        run = len(c[bt:]) - len(c[bt:].lstrip("`"))
        j = bt + run
        while (k := c.find("`" * run, j)) >= 0:
            e = k
            while e < len(c) and c[e] == "`":
                e += 1
            if e - k == run:
                return bt + run, e
            j = e
        return bt + run, bt + run

    def _link_tail(self, rb: int, link: Link | None = None) -> int:
        """Index of the last character of a link whose tail starts at `rb` (the "]")."""
        nxt = self.content[rb + 1: rb + 2]
        if nxt == "(":
            close = self._close_paren(rb + 1)
            if link is not None and link.kind != "href":
                s = self.content.find(f"{link.kind}:{link.target}", rb + 1, close)
                if s >= 0:
                    link.id_start = self._abs(s)
                    link.id_end = link.id_start + len(link.kind) + 1 + len(link.target)
            return close
        if nxt == "[":
            close = self.content.find("]", rb + 2)
            return close if close >= 0 else rb
        return rb

    def build(self, children):
        autolink = False
        tb = self.tb
        for ch in children:
            t = ch.type
            if t == "text":
                if not autolink:
                    pos = self._align(ch.content)
                    self._emit(ch.content, pos)
                    found = [p for p in pos if p >= 0]
                    if found:
                        self.cur = found[-1] + 1
            elif t in ("softbreak", "hardbreak"):
                tb.emit(" ", [-1])
                nl = self.content.find("\n", self.cur)
                if nl >= 0:
                    self.cur = nl + 1
            elif t == "code_inline":
                bt = self.content.find("`", self.cur)
                if bt >= 0:
                    lo, end = self._code_span(bt)
                    self._emit(ch.content, self._align(ch.content, lo), code=True)
                    self.cur = end
                else:
                    tb.gap()
            elif t == "image":
                st = self.content.find("![", self.cur)
                if st >= 0:
                    rb = self.content.find("]", st + 2)
                    self.cur = self._link_tail(rb) + 1 if rb >= 0 else st + 2
                tb.gap()
            elif t == "html_inline":
                p = self.content.find(ch.content, self.cur)
                if p >= 0:
                    self.cur = p + len(ch.content)
                    m = MARKER.match(ch.content)
                    if m:
                        self.inline_markers.append((m, self._abs(p)))
                        tb.gap()
            elif t == "link_open":
                if ch.markup in ("autolink", "linkify"):
                    autolink = True
                    continue
                kind, target = classify(str(ch.attrs.get("href", "")))
                p = self.content.find("[", self.cur)
                link = Link(kind, target, 0, src_start=self._abs(p), text_start=self._abs(p + 1) if p >= 0 else -1)
                if p >= 0:
                    self.cur = p + 1
                tb.open_link(link)
            elif t == "link_close":
                if autolink:
                    p = self.content.find(">", self.cur)
                    self.cur = p + 1 if p >= 0 else self.cur
                    autolink = False
                    tb.gap()
                    continue
                link = tb.close_link()
                if link is None:
                    continue
                rb = self.content.find("]", self.cur)
                if rb >= 0:
                    link.text_end = self._abs(rb)
                    end = self._link_tail(rb, link)
                    link.src_end = self._abs(end) + 1
                    self.cur = end + 1
        return tb.build(self.line, self.end_line, self.heading)


def _html_lines(tok, src_lines: list[str]) -> list[str]:
    """The source lines of an HTML block, with spaces instead of the marks of a list or a quote around it."""
    out = []
    lines = src_lines[tok.map[0]:tok.map[1]]
    for line, content in zip_longest(lines, tok.content.split("\n")[:len(lines)], fillvalue=""):
        at = max(0, line.find(content))
        out.append(" " * at + line[at:])
    return out


def _references(env: dict, source: str, starts: list[int]) -> list[Link]:
    """Where the page gives the targets of reference-style links to terms, as in `[t]: term:tiler`."""
    out = []
    for ref in [*env.get("references", {}).values(), *env.get("duplicate_refs", [])]:
        kind, target = classify(ref["href"])
        first, last = ref["map"]
        end = starts[last] if last < len(starts) else len(source)
        m = re.compile(rf"\]:[\s>]*<?({re.escape(ref['href'])})").search(source, starts[first], end)
        if kind in TAGGED and m:
            out.append(Link(kind, target, 0, id_start=m.start(1), id_end=m.end(1)))
    return out


def _key_line(lines: list[str], key: str) -> int:
    """The line of a front-matter key, or the first line of the front matter."""
    return next((i for i, ln in enumerate(lines, 1) if re.search(rf"\b{re.escape(key)}\s*:", ln)), 1)


def _strings(value) -> list[str]:
    """A front-matter list; a single value is a list of one."""
    if value is None:
        return []
    return [str(x) for x in value] if isinstance(value, list) else [str(value)]


def parse_markdown(path: Path, rel: str) -> Page:
    source = files.read(path)
    src_lines = source.split("\n")
    starts = line_starts(source)
    blocks = []
    markers: list[Marker] = []
    waiting: list[Marker] = []  # markers whose next block-level element hasn't been seen yet
    front: dict = {}
    front_lines: list[str] = []
    problems: list[tuple[int, str, list[str]]] = []
    used: dict[int, int] = {}
    prev = None
    env: dict = {}
    for tok in _md.parse(source, env):
        if waiting and tok.map and not (tok.type == "html_block" and tok.content.lstrip().startswith("<!--")):
            for m in waiting:
                m.next_lines = (tok.map[0] + 1, tok.map[1])
            waiting = []
        if tok.type == "front_matter":
            front_lines = src_lines[:tok.map[1]] if tok.map else []
            try:
                front = YAML(typ="safe").load(tok.content) or {}
            except Exception as e:
                line, problem = yaml_problem(e)
                problems.append((tok.map[0] + 1 + line if tok.map else 1,
                                 "The front matter isn't valid YAML, so wutt can't read this page's settings: "
                                 f"{problem}",
                                 []))
                front = {}
        elif tok.type == "html_block" and tok.map:
            html_blocks, html_markers, still_waiting = parse_fragment(source, starts, tok.map[0] + 1,
                                                                      _html_lines(tok, src_lines))
            blocks += html_blocks
            markers += html_markers
            waiting += still_waiting
        elif tok.type == "inline" and tok.map:
            heading = int(prev.tag[1]) if prev is not None and prev.type == "heading_open" else 0
            if tok.meta:   # a title, or the text of an element, which starts inside its line
                used[tok.map[0]] = tok.meta["column"]
            builder = _BlockBuilder(tok, heading, src_lines, starts, used)
            block = builder.build(tok.children or [])
            blocks.append(block)
            for m, at in builder.inline_markers:
                marker = parse_marker(m, at, source, starts)
                marker.block = block
                markers.append(marker)
        prev = tok
    meta = front.get("wutt") if isinstance(front, dict) else None
    if meta is not None and not isinstance(meta, dict):
        problems.append((_key_line(front_lines, "wutt"), "`wutt` must be a mapping, so wutt ignores it.",
                         ["write it as `wutt: {requires: [a.md]}`"]))
    meta = meta if isinstance(meta, dict) else {}
    problems += [(_key_line(front_lines, str(k)), *unknown_setting(str(k))) for k in meta if k not in PAGE_SETTINGS]
    return Page(path, rel, "md", source, starts, blocks, markers,
                requires=_strings(meta.get("requires")), requires_line=_key_line(front_lines, "requires"),
                ignore=_strings(meta.get("ignore")), ignore_line=_key_line(front_lines, "ignore"),
                settings_problems=problems, references=_references(env, source, starts))
