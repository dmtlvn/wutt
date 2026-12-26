"""How wutt compares text. The parsers and the glossary must agree on this, or no form would match."""

from __future__ import annotations

from typing import Literal

CodeSetting = bool | Literal["only"]   # whether a form counts in inline code too, or counts only there
CODE_SETTINGS: tuple[CodeSetting, ...] = (False, True, "only")
GAP = "\0"  # stands in for text that a form shouldn't see, so that none matches across it
_QUOTES = str.maketrans({"’": "'", "‘": "'", "“": '"', "”": '"'})


def straighten(text: str) -> str:
    """The text with straight quotes, and as long as before."""
    return text.translate(_QUOTES)


def normalise(text: str) -> str:
    return " ".join(straighten(text).split())
