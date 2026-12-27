"""What wutt knows about English words: their plurals, and how common they are.

Finding out is slow, so the answers are kept in a file in the user's home.
"""

from __future__ import annotations

from dataclasses import dataclass
from importlib.metadata import version
from pathlib import Path

from . import __version__, files

LONGEST_WORD = 100   # characters; what is longer isn't an English word, and looking for its plural could take minutes


def is_acronym(text: str) -> bool:
    letters = [c for c in text if c.isalpha()]
    return len(letters) >= 2 and all(c.isupper() for c in letters)


_ENGINES: tuple | None = None
_PLURALS: dict[str, list[str]] = {}  # word -> plurals; persisted, because importing inflect takes a second
_PLURALS_DIRTY = False


def _engines() -> tuple:
    global _ENGINES
    if _ENGINES is None:
        import inflect
        classical = inflect.engine()
        classical.classical(ancient=True)
        _ENGINES = (inflect.engine(), classical)
    return _ENGINES


def plurals(word: str) -> tuple[str, ...]:
    """Regular and classical plurals of one word ("index" gives "indexes" and "indices")."""
    global _PLURALS_DIRTY
    if not word[:1].isalpha() or len(word) > LONGEST_WORD:
        return ()
    if is_acronym(word):
        return (word + "s",)
    if word not in _PLURALS:
        out: list[str] = []
        for engine in _engines():
            try:
                p = engine.plural_noun(word)
            except Exception:  # noqa: S112 - inflect raises many kinds of error on odd words; they get no plural
                continue
            if p and p != word and p not in out:
                out.append(p)
        _PLURALS[word] = out
        _PLURALS_DIRTY = True
    return tuple(_PLURALS[word])


_ZIPF: dict[str, float] = {}  # word -> English frequency; persisted, so that a hook needn't read the word list
_ZIPF_DIRTY = False


def zipf(word: str) -> float:
    global _ZIPF_DIRTY
    if len(word) > LONGEST_WORD:
        return 0.0
    if word not in _ZIPF:
        from . import frequency
        _ZIPF[word] = frequency.zipf(word)
        _ZIPF_DIRTY = True
    return _ZIPF[word]


def variants(text: str, plural: bool) -> list[tuple[str, bool]]:
    """The literal itself and the plurals of its last word, each flagged as plural or not."""
    out = [(text, False)]
    if plural:
        head, _, last = text.rpartition(" ")
        out += [((head + " " + p).strip(), True) for p in plurals(last)]
    return out


def _sources() -> str:
    """What the answers in the cache come from: with other versions, they may be different."""
    return f"wutt {__version__}, inflect {version('inflect')}"


@dataclass
class _Saved:
    made_by: str
    plurals: dict[str, list[str]]
    zipf: dict[str, float]


MOST_SAVED = 20_000   # words of each kind: enough for many projects, and read in a few milliseconds


def _cache() -> Path:
    """The answers depend only on the words, so all projects share them. A project mustn't bring its own: with a wrong
    frequency for a term, wutt would no longer look for it in plain text (ADR 0037)."""
    return files.home() / "words.json"


def load_word_cache() -> None:
    saved = files.read_json(_cache(), _Saved)
    if saved and saved.made_by == _sources():
        _PLURALS.update(saved.plurals)
        _ZIPF.update(saved.zipf)


def save_word_cache() -> None:
    global _PLURALS_DIRTY, _ZIPF_DIRTY
    if not (_PLURALS_DIRTY or _ZIPF_DIRTY):
        return
    saved = _Saved(_sources(), dict([*_PLURALS.items()][-MOST_SAVED:]), dict([*_ZIPF.items()][-MOST_SAVED:]))
    if files.write_json(_cache(), vars(saved)):   # the latest words are at the end of each
        _PLURALS_DIRTY = _ZIPF_DIRTY = False
