"""A limit on the time that the patterns of a project may take: regular expressions in term entries (ADR 0006), and
file patterns in `wutt.yaml`.

Whoever wrote them may be a stranger, and the wrong pattern takes hours on a short text. A limit for each match isn't
enough, because docs have many paragraphs and a glossary many patterns. So what they take beyond the ordinary also has
a limit for all of them together.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Hashable
from time import perf_counter
from typing import Any

TOO_MUCH = (TimeoutError, MemoryError)   # what `regex` raises if a match takes more than it may
ORDINARY = 2e-7      # seconds that a pattern may take for each character: about ten times what most of them need
LAST_CHANCE = 0.01   # seconds that each pattern still gets when the others have used up the time for all


class TimeLimit:
    def __init__(self, seconds: float):
        self.left = seconds
        self.taken: defaultdict[Hashable, float] = defaultdict(float)   # by each pattern

    def run(self, pattern: Hashable, find: Callable[..., Any], text: str, limit: float) -> Any:
        """`find(text, timeout=...)`, where `find` belongs to `pattern`. Raises one of TOO_MUCH if it takes too long, or
        if the time for all patterns is over and this one had a part in that."""
        if self.left <= 0 and self.taken[pattern] > LAST_CHANCE:
            raise TimeoutError
        start = perf_counter()
        try:
            return find(text, timeout=min(limit, max(self.left, LAST_CHANCE)))
        finally:
            extra = perf_counter() - start - ORDINARY * (len(text) + 100)
            if extra > 0:
                self.taken[pattern] += extra
                self.left -= extra
