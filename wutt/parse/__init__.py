"""Parsers that turn Markdown and HTML pages into the same page model."""

from pathlib import Path

from .html import parse_html
from .markdown import parse_markdown
from .model import TAGGED, Block, Link, Marker, Page

MARKDOWN = (".md", ".markdown")
HTML = (".html", ".htm")


def parse_page(path: Path, rel: str) -> Page:
    return parse_html(path, rel) if path.suffix.lower() in HTML else parse_markdown(path, rel)


__all__ = ["HTML", "MARKDOWN", "TAGGED", "Block", "Link", "Marker", "Page", "parse_page"]
