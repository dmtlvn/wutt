"""How common a word is in English, from the word list in `wutt/data` (ADR 0018)."""

from __future__ import annotations

import gzip
import math
import re
from functools import cache
from importlib import resources

import regex

TOKEN = regex.compile(r"(?=\w).+?\b", regex.V1 | regex.WORD)   # Unicode's word boundaries: "node.js" is one word
NUMBER = re.compile(r"\d[\d.,]+")                             # listed with zeros for its digits: "000" for "404"


@cache
def _words() -> str:
    """The list: each word stands between spaces, and line n, from 0, has the words that make up 10^(-n/100) of text."""
    return gzip.decompress((resources.files("wutt") / "data/english.txt.gz").read_bytes()).decode("utf-8")


def _listed(token: str) -> float:
    words = _words()
    at = words.find(f" {token} ")
    return 0.0 if at < 0 else 10 ** (-words.count("\n", 0, at) / 100)


def _share(digits: str) -> float:
    """How many of the numbers with this many digits are this one, by Benford's law."""
    if len(digits) == 4 and 1800 <= int(digits) < 2040:   # a year, most likely
        return 0.01
    first = int(digits[0])
    share = (math.log10(1 + 1 / first) if first else 0.01) / 10 ** (len(digits) - 1)
    return share / 10 if len(digits) == 4 else share


def zipf(word: str) -> float:
    """The frequency of a word on the Zipf scale: 3 is once per million words, 6 once per thousand, 0 not listed."""
    rarity = 0.0
    for token in TOKEN.findall(word.replace("’", "'")):
        token = token.strip("'").casefold()
        frequency = _listed(NUMBER.sub(lambda m: re.sub(r"\d", "0", m[0]), token))
        for number in NUMBER.findall(token):
            frequency *= math.prod(_share(digits) for digits in re.findall(r"\d+", number))
        if not frequency:
            return 0.0
        rarity += 1 / frequency
    return max(0.0, round(9 - math.log10(rarity), 2)) if rarity else 0.0
