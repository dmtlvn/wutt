"""Parsers that turn Markdown and HTML pages into the same page model."""

from pathlib import Path

from .html import parse_html
from .markdown import parse_markdown
from .model import TAGGED, Block, Link, Marker, Page, TermLinkKind, line_starts, position

MARKDOWN = (".md", ".markdown")
HTML = (".html", ".htm")
PAGES = (*MARKDOWN, *HTML)


def is_page_name(name: str) -> bool:
    return name.lower().endswith(PAGES)


def parse_page(path: Path, rel: str) -> Page:
    return parse_html(path, rel) if path.suffix.lower() in HTML else parse_markdown(path, rel)


__all__ = ["HTML", "MARKDOWN", "PAGES", "TAGGED", "Block", "Link", "Marker", "Page", "TermLinkKind", "is_page_name",
           "line_starts", "parse_page", "position"]
