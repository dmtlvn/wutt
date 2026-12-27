"""Markdown inside containers that standard Markdown doesn't know (ADR 0022).

These are MkDocs admonitions (`!!! note`, `??? note`), content tabs (`=== "Tab"`) and HTML elements with a
`markdown` attribute. The rule only finds where a container starts and ends. markdown-it then parses the lines in
between, in place, so everything inside keeps its position in the source.

The title of an admonition or a tab counts as a heading, because a reader sees it as one, but it starts no section.
"""

from __future__ import annotations

import re
from time import perf_counter

from markdown_it import MarkdownIt
from markdown_it.rules_block import StateBlock

INDENT = 4
TYPE = r"[\w-]+(?: +[\w-]+)*"
TITLED = re.compile(rf'(?:(?:!!!|\?\?\?\+?) *(?:{TYPE}(?: +"(?P<title>.*)")?|"(?P<only>.*)")'
                    r'|===[!+]* +"(?P<tab>.*)") *$')
TITLE_TAG = "h7"        # like a heading, but below every real one, so it starts no section
ELEMENT = re.compile(r"<([a-z][\w-]*)(?P<attributes>\s[^<>]*)>(?: *|(?P<text>.*)</\1 *> *)$", re.IGNORECASE)
IS_MARKDOWN = re.compile(r"""\smarkdown(?:=(["']?)(?:1|block|span)?\1)?(?=\s|$)""", re.IGNORECASE)
ONE_LINE = re.compile(r"<([a-z][\w-]*+).*</\1 *> *$", re.IGNORECASE)   # `*+`: a shorter name isn't worth a try
IN_ELEMENT = "wutt_in_element"
DEADLINE = "wutt_deadline"


class TooSlow(Exception):
    """markdown-it can take minutes for a page of 100 KB whose blocks alternate in a certain way."""


def _time_limit(source: str) -> float:
    """Seconds for a page: far more than a slow computer needs for an ordinary one."""
    return 5 + len(source) / 50_000


def containers_plugin(md: MarkdownIt) -> None:
    md.block.ruler.before("fence", "wutt_container", _container,
                          {"alt": ["paragraph", "reference", "blockquote", "list"]})


def _container(state: StateBlock, start: int, end: int, silent: bool) -> bool:
    if perf_counter() > state.env.setdefault(DEADLINE, perf_counter() + _time_limit(state.src)):
        raise TooSlow   # here, because markdown-it asks this rule at the start of every block
    if state.is_code_block(start):
        return False
    begin = state.bMarks[start] + state.tShift[start]
    line = state.src[begin:state.eMarks[start]]
    if m := TITLED.match(line):
        if not silent:
            group = next((g for g in ("title", "only", "tab") if m.group(g)), None)
            _open(state, start, last := _end_of_indented(state, start, end))
            if group:
                _text(state, start, TITLE_TAG, m.group(group), begin + m.start(group) - state.bMarks[start])
            _parse_inside(state, start + 1, last, state.sCount[start] + INDENT)
            _close(state, last)
        return True
    m = ELEMENT.match(line)
    if m and not IS_MARKDOWN.search(m.group("attributes")):
        m = None
    if m and m.group("text") is not None:
        if not silent:
            _text(state, start, "p", m.group("text"), begin + m.start("text") - state.bMarks[start])
            state.line = start + 1
        return True
    if m:
        last = _end_of_element(state, m.group(1), start, end)
        if not silent:
            _open(state, start, last)
            state.env[IN_ELEMENT] = state.env.get(IN_ELEMENT, 0) + 1
            _parse_inside(state, start + 1, last, state.blkIndent)
            state.env[IN_ELEMENT] -= 1
            _close(state, min(last + 1, end))
        return True
    if state.env.get(IN_ELEMENT) and ONE_LINE.match(line):
        # Such as <summary>: elsewhere, HTML goes on until the next blank line.
        if not silent:
            token = state.push("html_block", "", 0)
            token.content, token.map = line, [start, start + 1]
            state.line = start + 1
        return True
    return False


def _end_of_indented(state: StateBlock, start: int, end: int) -> int:
    last = start + 1
    for n in range(start + 1, end):
        if state.isEmpty(n):
            continue
        if state.sCount[n] < state.sCount[start] + INDENT:
            break
        last = n + 1
    return last


def _end_of_element(state: StateBlock, name: str, start: int, end: int) -> int:
    """The line that closes an element, or the end of the text around it."""
    tag = re.compile(rf"<(/?){re.escape(name)}\b", re.IGNORECASE)
    depth = 0
    for n in range(start, end):
        for m in tag.finditer(state.src, state.bMarks[n], state.eMarks[n]):
            depth += -1 if m.group(1) else 1
            if depth == 0:
                return n
    return end


def _open(state: StateBlock, start: int, last: int) -> None:
    state.push("container_open", "div", 1).map = [start, last]


def _close(state: StateBlock, line: int) -> None:
    state.push("container_close", "div", -1)
    state.line = line


def _text(state: StateBlock, line: int, tag: str, text: str, column: int) -> None:
    """A title or a paragraph that starts somewhere inside its line."""
    kind = "paragraph" if tag == "p" else "heading"
    state.push(f"{kind}_open", tag, 1).map = [line, line + 1]
    token = state.push("inline", "", 0)
    token.content, token.map, token.children, token.meta = text, [line, line + 1], [], {"column": column}
    state.push(f"{kind}_close", tag, -1)


def _parse_inside(state: StateBlock, start: int, last: int, indent: int) -> None:
    saved = state.lineMax, state.blkIndent, state.parentType
    state.lineMax, state.blkIndent, state.parentType = last, indent, "container"
    state.md.block.tokenize(state, start, last)
    state.lineMax, state.blkIndent, state.parentType = saved
