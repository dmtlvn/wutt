"""Changes to the glossary that `wutt term` makes: new, renamed and deprecated terms."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

from ruamel.yaml import YAML

from . import files
from .diagnostics import Edit, replace_spans
from .facts import Facts
from .glossary import ENTRY_FILES, Entry, Term
from .parse import TAGGED, Page
from .project import leads_out, make_sure_it_stays

NO_WRAP = 4096   # a line length that no entry reaches, so that a summary stays on one line


class UnreadableEntry(Exception):
    """A term can't have an ID, because a file that wutt can't read has it."""


def _make_sure_nobody_has(facts: Facts, term_id: str) -> None:
    """The terms don't show every ID that is taken: an entry with a mistake in it isn't among them."""
    folder = facts.root / facts.config.glossary_folder
    for path in (folder / f"{term_id}{suffix}" for suffix in ENTRY_FILES):
        if path.exists():
            rel = path.relative_to(facts.root).as_posix()
            why = next((p.message for p in facts.glossary.problems if p.rel == rel), "it isn't a term entry")
            raise UnreadableEntry(f"{rel} exists, but wutt can't read it: {why.rstrip('.')}, so it stays as it is. "
                                  "Repair it, or delete it if nobody needs it.")


def create(facts: Facts, term_id: str, entry: dict[str, Any]) -> Path:
    """Write a term entry. Raises pydantic's ValidationError, and writes nothing, if it isn't valid."""
    folder = facts.root / facts.config.glossary_folder
    path = folder / f"{term_id}.yaml"
    make_sure_it_stays(path, facts.root, facts.config)
    _make_sure_nobody_has(facts, term_id)
    Entry.model_validate(entry)
    folder.mkdir(parents=True, exist_ok=True)
    yaml = YAML()
    yaml.default_flow_style = False
    yaml.width = NO_WRAP
    _write(yaml, entry, path)
    return path


def rename(facts: Facts, old: str, new: str) -> int:
    """Change a term ID in the glossary and in every link. Returns the number of links.

    Leaves out what a symlink outside the project leads to. `still_named` then finds it.
    """
    make_sure_it_stays(facts.root / facts.config.glossary_folder, facts.root, facts.config)
    _make_sure_nobody_has(facts, new)
    count = 0
    for pf in facts.pages.values():
        edits = _id_edits(pf.page, old, new)
        if edits and not leads_out(facts.root / pf.rel, facts.root, facts.config):
            files.write(pf.page.path, replace_spans(pf.page.source, edits))
            count += len(edits)
    for other in facts.terms.values():
        if other.replaced_by == old and not leads_out(_place(facts, other), facts.root, facts.config):
            deprecate(facts, other, new)
    path = facts.terms[old].path
    path.rename(path.with_name(f"{new}.yaml"))
    return count


def _id_edits(page: Page, old: str, new: str) -> list[Edit]:
    links = [link for block in page.blocks for link in block.links
             if link.kind in TAGGED and link.target == old and link.id_start >= 0]
    links += [link for link in page.references if link.target == old]
    return [Edit(link.id_start, link.id_end, page.source[link.id_start:link.id_end].removesuffix(old) + new)
            for link in links]


def still_named(facts: Facts, old: str) -> list[str]:
    """Where a page or an entry names an ID that is gone, after a rename: the parser couldn't tell where the ID is
    written, or the file is outside the project."""
    links = [f"{pf.rel}:{pf.page.position(site.link.src_start)[0]}" for pf in facts.pages.values()
             for site in pf.unknown_terms if site.link.target == old]
    return links + [f"{t.rel}:{t.line('deprecated')}" for t in facts.terms.values() if t.replaced_by == old]


def _place(facts: Facts, term: Term) -> Path:
    """Where an entry is in the project. Its `path` may already be behind a symlink."""
    return facts.root / facts.config.glossary_folder / term.path.name


def deprecate(facts: Facts, term: Term, replacement: str | None) -> None:
    """Mark a term as retired, in favour of another if there is one."""
    path = _place(facts, term)
    make_sure_it_stays(path, facts.root, facts.config)
    yaml = YAML(typ="rt")
    entry = yaml.load(files.read(path))
    entry["deprecated"] = replacement or True
    _write(yaml, entry, path)


def _write(yaml: YAML, entry: Any, path: Path) -> None:
    text = io.StringIO()
    yaml.dump(entry, text)
    files.write(path, text.getvalue())
