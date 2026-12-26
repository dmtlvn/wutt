"""How wutt compares text, and how it prints text that others wrote.

The parsers and the glossary must agree on the first, or no form would match.
"""

from __future__ import annotations

import re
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


LONGEST = 500   # characters of one part of a report, such as a message; a summary has only a sentence or two
_KEPT = "\t\u200c\u200d"   # tabs, and what joins the parts of an emoji, or of a word in some languages
# What Unicode tells programs not to show, and Python takes for printable all the same. The two that choose how an emoji
# looks, U+FE0E and U+FE0F, aren't here.
_HIDDEN = re.compile("[\u034f\u115f\u1160\u17b4\u17b5\u180b-\u180f\u3164\ufe00-\ufe0d\uffa0\U000e0100-\U000e01ef]")


def one_line(text: str, limit: int | None = None) -> str:
    """Text from pages, term entries, settings or file names, made safe to print for an agent, a terminal or a CI log.

    Whoever wrote it may be a stranger. It could add lines that look like wutt's own, or hide something that an agent
    reads and a person doesn't see. So line breaks, control characters and invisible characters show as escapes, such
    as `\\n`. What is longer than `limit` loses its middle. Output for programs, such as JSON, doesn't need this.
    """
    if not text.isprintable() or _HIDDEN.search(text):
        text = "".join(c if (c.isprintable() or c in _KEPT) and not _HIDDEN.match(c)
                       else c.encode("unicode_escape").decode() for c in text)
    text = text.replace("##[", "##\\[")   # GitHub obeys commands such as `##[add-mask]` anywhere in a line of a log
    if limit is None or len(text) <= limit:
        return text
    end = limit // 3
    return f"{text[:limit - end]}... [{len(text) - limit} characters left out] ...{text[-end:]}"
