"""The question an agent gets before it stops: which names in its text would a newcomer not know? (ADR 0024)

wutt only knows the terms in the glossary. Finding the others takes a reader, and the agent is one.
"""

from __future__ import annotations

import os
import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from .agents import MAX_SESSIONS
from .files import git, read, recall, remember
from .skill import default_command
from .text import one_line

STATE = "review"
MIN_NEW_WORDS = 20   # on a page: about a sentence is worth another look
NOT_TEXT = re.compile(
    r"\A---\n.*?\n---\n"                                             # front matter
    r"|^[ \t]*(?P<fence>`{3,}|~{3,}).*?^[ \t]*(?P=fence)[`~]*[ \t]*$"
    r"|<(?P<tag>script|style|pre|code)\b.*?</(?P=tag)\s*>|<!--.*?-->|<[^<>]*>"
    r"|`[^`\n]+`|(?<=\])\([^()\n]*\)", re.DOTALL | re.MULTILINE | re.IGNORECASE)

QUESTION = """\
wutt: before you finish, read what you wrote once more, as a newcomer would: {pages}
wutt only knows the names in the glossary, so finding the others is your part.
1. List the names in your text that a competent programmer who is new to this project wouldn't know, or would take in \
their everyday sense: concepts, parts, formats, roles and abbreviations, even those that seem obvious to you. Look \
hardest for names you came up with while writing, and for names from the code that the text uses without saying what \
they are. Leave out identifiers in code style and general computing words in their usual sense.
2. Compare the list with the glossary: `{wutt} term list`.
3. Settle each name that isn't there in the way that helps the reader most:
   - say it in plain words instead, if the reader doesn't need the name;
   - use the glossary's name, if the concept already has one;
   - explain it in a few words where it first appears, if the reader needs it only there;
   - register it with `{wutt} term new`, and explain it where the reader first needs it, marked with a definition \
link such as `[name](def:ID)`, if the docs will use it again.
Don't register a name only to have it on the list. If every name is clear, change nothing. End with one line for the \
user that says what you registered and what you reworded.\
"""


@dataclass
class Record:
    """What wutt remembers for a session."""
    asked: bool = False
    before: Mapping[str, Mapping[str, int]] = field(default_factory=dict)   # what each page it changed said, by word


def words(text: str) -> Counter[str]:
    """How often a page uses each word in its text, roughly: without code, markup and the targets of links."""
    return Counter(re.findall(r"[^\W\d_]{2,}", NOT_TEXT.sub(" ", text).lower()))


def note(root: Path, session: str, pages: list[Path], gone: list[Path], since: float) -> None:
    """Remember what pages said before this session first changed them, going by the last commit before `since`.

    The text of a page that is gone counts for all of them, because moving text doesn't make it new.
    """
    record = recall(root, STATE, session, Record) or Record()
    before = dict(record.before)
    new = [p for p in pages if p.relative_to(root).as_posix() not in before]
    if new:
        commit = (git(root, "rev-list", "-1", f"--min-age={int(since)}", "HEAD") or "").strip()

        def committed(path: Path) -> Counter[str]:
            real = Path(os.path.relpath(path.resolve(), root)).as_posix()   # Git has no text for a symlink
            return words((commit and git(root, "show", f"{commit}:./{real}")) or "")
        moved = sum((committed(p) for p in gone), Counter())
        for page in new:
            before[page.relative_to(root).as_posix()] = committed(page) + moved
        remember(root, STATE, session, {"asked": record.asked, "before": before}, MAX_SESSIONS)


def ask(root: Path, session: str, again: bool) -> str:
    """The question about the pages this session wrote on, or nothing. `again` says that a stop hook held it before."""
    record = recall(root, STATE, session, Record) or Record()
    before = record.before
    now = {rel: words(read(root / rel)) for rel in before if (root / rel).is_file()}
    if again and record.asked:
        # Settled, so from here on only later text is new.
        remember(root, STATE, session, {"asked": False, "before": now}, MAX_SESSIONS)
        return ""
    pages = [rel for rel, count in now.items() if (count - Counter(before[rel])).total() >= MIN_NEW_WORDS]
    if not pages:
        return ""
    if not remember(root, STATE, session, {"asked": True, "before": before}, MAX_SESSIONS):
        return ""   # otherwise the agent would hear the question each time it wants to stop
    return QUESTION.format(pages=", ".join(one_line(p) for p in sorted(pages)), wutt=default_command(root))
