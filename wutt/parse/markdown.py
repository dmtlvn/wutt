"""Markdown pages, parsed with markdown-it-py.

markdown-it-py gives line ranges for blocks but no positions for inline tokens, so each inline
token's children are aligned against the block's raw source to recover columns.
"""

from __future__ import annotations

import html
import re
from itertools import zip_longest
from pathlib import Path
from typing import Any, ClassVar

from markdown_it import MarkdownIt
from mdit_py_plugins.front_matter import front_matter_plugin

from .. import files, yaml_files
from .containers import containers_plugin
from .html import parse_fragment
from .model import (
    MARKER,
    PAGE_SETTINGS,
    TAGGED,
    Block,
    Link,
    Marker,
    Page,
    SettingsProblem,
    TextBuilder,
    classify,
    line_starts,
    parse_marker,
    unknown_setting,
)

_MARKUP = set("*_~ \t\n\\")
BACKTICKS = re.compile(r"`+")
ENTITY = re.compile(r"&(?:#\d{1,7}|#[xX][0-9a-fA-F]{1,6}|[a-zA-Z][a-zA-Z0-9]{1,31});")
_md = MarkdownIt("commonmark").enable("table").use(front_matter_plugin).use(containers_plugin)


class _BlockBuilder:
    """Builds the block of one inline token, whose children don't say where in the source they are.

    `cur` is the place in the token's raw content up to which the children are found.
    """

    def __init__(self, tok, heading: int, src_lines: list[str], starts: list[int], used: dict[int, int]):
        self.content = tok.content
        self.offsets = self._content_offsets(tok.map[0], src_lines, starts, used)
        self.line, self.end_line, self.heading = tok.map[0] + 1, tok.map[1], heading
        self.tb = TextBuilder()
        self.cur = 0
        self.in_autolink = False
        self.inline_markers: list[tuple[re.Match, int]] = []   # with the source offset of each

    def build(self, children) -> Block:
        for child in children:
            handle = self.HANDLERS.get(child.type)
            if handle is not None:
                handle(self, child)
        return self.tb.build(self.line, self.end_line, self.heading)

    # -- one method for each kind of child ----------------------------------------

    def _text(self, child) -> None:
        if self.in_autolink:
            return
        positions, self.cur = self._align(child.content, self.cur)
        self._emit(child.content, positions)

    def _line_break(self, child) -> None:
        self.tb.emit(" ", [-1])
        self._skip_past("\n")

    def _code(self, child) -> None:
        opening = self.content.find("`", self.cur)
        if opening < 0:
            self.tb.gap()
            return
        start, self.cur = self._code_span(opening)
        self._emit(child.content, self._align(child.content, start, in_code=True)[0], code=True)

    def _image(self, child) -> None:
        start = self.content.find("![", self.cur)
        if start >= 0:
            bracket = self.content.find("]", start + 2)
            self.cur = self._link_end(bracket) + 1 if bracket >= 0 else start + 2
        self.tb.gap()

    def _html(self, child) -> None:
        start = self.content.find(child.content, self.cur)
        if start < 0:
            return
        self.cur = start + len(child.content)
        if marker := MARKER.match(child.content):
            self.inline_markers.append((marker, self._source_offset(start)))
            self.tb.gap()

    def _link_open(self, child) -> None:
        if child.markup in ("autolink", "linkify"):
            self.in_autolink = True
            return
        kind, target = classify(str(child.attrs.get("href", "")))
        link = Link(kind, target, 0)
        bracket = self.content.find("[", self.cur)
        if bracket >= 0:
            link.src_start, link.text_start = self._source_offset(bracket), self._source_offset(bracket + 1)
            self.cur = bracket + 1
        self.tb.open_link(link)

    def _link_close(self, child) -> None:
        if self.in_autolink:
            self.in_autolink = False
            self._skip_past(">")
            self.tb.gap()
            return
        link = self.tb.close_link()
        bracket = self.content.find("]", self.cur)
        if link is None or bracket < 0:
            return
        end = self._link_end(bracket)
        link.text_end, link.src_end = self._source_offset(bracket), self._source_offset(end) + 1
        self._locate_id(link, bracket, end)
        self.cur = end + 1

    HANDLERS: ClassVar = {"text": _text, "softbreak": _line_break, "hardbreak": _line_break, "code_inline": _code,
                          "image": _image, "html_inline": _html, "link_open": _link_open, "link_close": _link_close}

    # -- finding places in the source ---------------------------------------------

    def _content_offsets(self, first: int, src_lines: list[str], starts: list[int], used: dict[int, int]) -> list[int]:
        """Source offset of every character of the inline token's raw content."""
        out: list[int] = []
        for ln, text in enumerate(self.content.split("\n"), first):
            if ln >= len(src_lines):
                out += [-1] * (len(text) + 1)
                continue
            start = used.get(ln, 0)
            column = max(src_lines[ln].find(text, start), start) if text else start
            used[ln] = column + len(text)
            base = starts[ln] + column
            out += range(base, base + len(text))
            out.append(starts[ln] + len(src_lines[ln]))  # the newline
        return out[:len(self.content)]

    def _source_offset(self, p: int) -> int:
        return self.offsets[p] if 0 <= p < len(self.offsets) else -1

    def _emit(self, text: str, positions: list[int], code: bool = False) -> None:
        self.tb.emit(text, [self._source_offset(p) for p in positions], code)

    def _skip_past(self, end: str) -> None:
        p = self.content.find(end, self.cur)
        if p >= 0:
            self.cur = p + 1

    def _align(self, text: str, start: int, in_code: bool = False) -> tuple[list[int], int]:
        """Where in the content each character of a child's text is, or -1, and where the text ends."""
        at = self.content.find(text, start)
        if at >= 0 and set(self.content[start:at]) <= _MARKUP:
            return list(range(at, at + len(text))), at + len(text)
        positions = []  # escapes, entities or line breaks: align character by character
        for ch in text:
            at, start = self._character(ch, start, in_code)
            positions.append(at)
        return positions, start

    def _character(self, ch: str, start: int, in_code: bool) -> tuple[int, int]:
        """Where the source of a character is, and where it ends, or -1 and `start`.

        Outside code, it may be an entity, such as `&#91;` for a "[" that would otherwise start a link.
        """
        at = start
        while at < min(start + 16, len(self.content)):
            entity = None if in_code else ENTITY.match(self.content, at)
            written = html.unescape(entity[0]) if entity else ""
            if entity and written != entity[0]:
                if written.startswith(ch):
                    return at, entity.end()
                at = entity.end()
            elif self.content[at] == ch:
                return at, at + 1
            else:
                at += 1
        return -1, start

    def _code_span(self, opening: int) -> tuple[int, int]:
        """Where the content starts, and the end, of the code span whose first backtick is at `opening`."""
        runs = BACKTICKS.finditer(self.content, opening)
        start = next(runs).end()
        end = next((run.end() for run in runs if len(run[0]) == start - opening), start)
        return start, end

    def _link_end(self, bracket: int) -> int:
        """The last character of a link or an image whose text ends with the "]" at `bracket`."""
        after = self.content[bracket + 1: bracket + 2]
        if after == "(":
            return self._closing_parenthesis(bracket + 1)
        if after == "[":
            return max(self.content.find("]", bracket + 2), bracket)
        return bracket

    def _closing_parenthesis(self, opening: int) -> int:
        depth, p = 0, opening
        while p < len(self.content):
            ch = self.content[p]
            if ch == "\\":
                p += 1
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    return p
            p += 1
        return len(self.content) - 1

    def _locate_id(self, link: Link, bracket: int, end: int) -> None:
        """Note where the source of a term link has its kind and ID, unless they are in a reference elsewhere."""
        if link.kind == "href" or self.content[bracket + 1: bracket + 2] != "(":
            return
        destination = f"{link.kind}:{link.target}"
        start = self.content.find(destination, bracket + 1, end)
        if start >= 0:
            link.id_start = self._source_offset(start)
            link.id_end = link.id_start + len(destination)


def _html_lines(tok, src_lines: list[str]) -> list[str]:
    """The source lines of an HTML block, with spaces instead of the marks of a list or a quote around it."""
    out = []
    lines = src_lines[tok.map[0]:tok.map[1]]
    for line, content in zip_longest(lines, tok.content.split("\n")[:len(lines)], fillvalue=""):
        at = max(0, line.find(content))
        out.append(" " * at + line[at:])
    return out


def _strings(value) -> list[str]:
    """A front-matter list; a single value is a list of one."""
    if value is None:
        return []
    return [str(x) for x in value] if isinstance(value, list) else [str(value)]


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


def _page_settings(front_matter) -> dict[str, Any]:
    """What the front matter of a page sets, as arguments for `Page`."""
    above = front_matter.map[0] + 1   # the lines before its text
    try:
        front, lines = yaml_files.parse(front_matter.content)
    except yaml_files.YamlError as e:
        message = f"The front matter isn't valid YAML, so wutt can't read this page's settings: {e.problem}"
        return {"settings_problems": [SettingsProblem(above + e.line, message, [])]}
    settings = front.get("wutt") if isinstance(front, dict) else None

    def line(key: str) -> int:
        """The line of a page setting. Other tools may have a key of the same name."""
        return above + lines.get(f"wutt.{key}", lines.get("wutt", 1))
    if settings is None:
        return {}
    if not isinstance(settings, dict):
        return {"settings_problems": [SettingsProblem(
            line(""), "`wutt` must be a mapping, so wutt ignores it.",
            ["write it as `wutt: {requires: [a.md]}`"])]}
    return {"requires": _strings(settings.get("requires")), "requires_line": line("requires"),
            "ignore": _strings(settings.get("ignore")), "ignore_line": line("ignore"),
            "settings_problems": [unknown_setting(line(key), key) for key in settings if key not in PAGE_SETTINGS]}


def parse_markdown(path: Path, rel: str) -> Page:
    source = files.read(path)
    src_lines, starts = source.split("\n"), line_starts(source)
    blocks: list[Block] = []
    markers: list[Marker] = []
    waiting: list[Marker] = []  # markers whose next block-level element hasn't been seen yet
    settings: dict[str, Any] = {}
    used: dict[int, int] = {}   # line -> the column up to which its text is in a block
    heading = 0
    env: dict = {}
    for tok in _md.parse(source, env):
        if waiting and tok.map and not (tok.type == "html_block" and tok.content.lstrip().startswith("<!--")):
            for marker in waiting:
                marker.next_lines = (tok.map[0] + 1, tok.map[1])
            waiting = []
        if tok.type == "front_matter":
            settings = _page_settings(tok)
        elif tok.type == "html_block" and tok.map:
            html_blocks, html_markers, still_waiting = parse_fragment(source, starts, tok.map[0] + 1,
                                                                      _html_lines(tok, src_lines))
            blocks += html_blocks
            markers += html_markers
            waiting += still_waiting
        elif tok.type == "inline" and tok.map:
            if tok.meta:   # a title, or the text of an element, which starts inside its line
                used[tok.map[0]] = tok.meta["column"]
            builder = _BlockBuilder(tok, heading, src_lines, starts, used)
            blocks.append(builder.build(tok.children or []))
            for match, offset in builder.inline_markers:
                markers.append(parse_marker(match, offset, source, starts))
                markers[-1].block = blocks[-1]
        heading = int(tok.tag[1]) if tok.type == "heading_open" else 0   # the level of the text that comes next
    return Page(path, rel, "md", source, starts, blocks, markers, references=_references(env, source, starts),
                **settings)
