"""The question an agent gets before it stops: which names in its text would a newcomer not know? (ADR 0024)

wutt only knows the terms in the glossary. Finding the others takes a reader, and the agent is one.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from .agents import MAX_SESSIONS
from .files import committed, git, read, recall, remember
from .skill import default_command
from .text import one_line

STATE = "review"
# What wutt remembers for a session: whether it was asked, and how often each page that it changed used each word before
Record = tuple[bool, dict[str, dict[str, int]]]
MIN_NEW_WORDS = 20   # on a page: about a sentence is worth another look
# Where something starts that isn't text: the front matter, fenced code, HTML, code, or the target of a link
NOT_TEXT = re.compile(r"\A(?P<front>---\n)|^[ \t]*(?P<fence>`{3,}+(?![^\n]*`)|~{3,})"
                      r"|<(?P<tag>script|style|pre|code)\b[^<>]*>?|(?P<comment><!--)|<[^<>]*>"
                      r"|`[^`\n]+`|(?<=\])\([^()\n]*\)", re.MULTILINE | re.IGNORECASE)
ENDS = {"front": r"^---\n", "fence": r"^[ \t]*{}[`~]*[ \t]*$", "tag": r"</{}\s*>", "comment": "-->"}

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


def words(text: str) -> Counter[str]:
    """How often a page uses each word in its text, roughly: without code, markup and the targets of links."""
    return Counter(re.findall(r"[^\W\d_]{2,}", _only_text(text).lower()))


def _only_text(text: str) -> str:
    """One expression for all of `NOT_TEXT` with its ends would look for a missing end again and again."""
    out, at = [], 0
    endless: set[str] = set()   # the ends that don't come after `at`
    while m := NOT_TEXT.search(text, at):
        out.append(text[at:m.start()])
        at = m.end()
        end = ENDS[m.lastgroup].format(m[m.lastgroup].lower()) if m.lastgroup else ""
        if end and end not in endless:
            if closed := re.compile(end, re.MULTILINE | re.IGNORECASE).search(text, at):
                at = closed.end()
            else:
                endless.add(end)
    return " ".join([*out, text[at:]])


def note(root: Path, session: str, pages: list[Path], gone: list[Path], since: float) -> None:
    """Remember what pages said before this session first changed them, going by the last commit before `since`.

    The text of a page that is gone counts for all of them, because moving text doesn't make it new.
    """
    record = recall(root, STATE, session, Record) or (False, {})
    before = record[1]
    new = [p for p in pages if p.relative_to(root).as_posix() not in before]
    if new:
        commit = (git(root, "rev-list", "-1", f"--min-age={int(since)}", "HEAD") or b"").decode().strip()
        texts = (committed(root, commit, [*new, *gone]) if commit else None) or {}
        was = {path: words(text.decode("utf-8", "replace")) for path, text in texts.items()}
        moved = sum((was.get(p, Counter()) for p in gone), Counter())
        for page in new:
            before[page.relative_to(root).as_posix()] = was.get(page, Counter()) + moved
        remember(root, STATE, session, record, MAX_SESSIONS)


def ask(root: Path, session: str, again: bool) -> str:
    """The question about the pages this session wrote on, or nothing. `again` says that a stop hook held it before."""
    asked, before = recall(root, STATE, session, Record) or (False, {})
    now = {rel: words(read(root / rel)) for rel in before if (root / rel).is_file()}
    if again and asked:
        # Settled, so from here on only later text is new.
        remember(root, STATE, session, (False, now), MAX_SESSIONS)
        return ""
    pages = [rel for rel, count in now.items() if (count - Counter(before[rel])).total() >= MIN_NEW_WORDS]
    if not pages:
        return ""
    if not remember(root, STATE, session, (True, before), MAX_SESSIONS):
        return ""   # otherwise the agent would hear the question each time it wants to stop
    return QUESTION.format(pages=", ".join(one_line(p) for p in sorted(pages)), wutt=default_command(root))
