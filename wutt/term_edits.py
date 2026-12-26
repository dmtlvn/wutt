"""Changes to the glossary that `wutt term` makes: new, renamed and deprecated terms."""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

from ruamel.yaml import YAML

from . import files
from .diagnostics import Edit, replace_spans
from .facts import Facts
from .glossary import Entry
from .parse import TAGGED, Page

NO_WRAP = 4096   # a line length that no entry reaches, so that a summary stays on one line


def create(facts: Facts, term_id: str, entry: dict[str, Any]) -> Path:
    """Write a term entry. Raises pydantic's ValidationError, and writes nothing, if it isn't valid."""
    Entry.model_validate(entry)
    folder = facts.root / facts.config.glossary_folder
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{term_id}.yaml"
    yaml = YAML()
    yaml.default_flow_style = False
    yaml.width = NO_WRAP
    _write(yaml, entry, path)
    return path


def rename(facts: Facts, old: str, new: str) -> int:
    """Change a term ID in the glossary and in every link. Returns the number of links."""
    count = 0
    for pf in facts.pages.values():
        edits = _id_edits(pf.page, old, new)
        if edits:
            files.write(pf.page.path, replace_spans(pf.page.source, edits))
            count += len(edits)
    for other in facts.terms.values():
        if other.replaced_by == old:
            deprecate(other.path, new)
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
    """Where a link names an ID that is gone, after a rename: the parser couldn't tell where the ID is written."""
    return [f"{pf.rel}:{pf.page.position(site.link.src_start)[0]}" for pf in facts.pages.values()
            for site in pf.unknown_terms if site.link.target == old]


def deprecate(path: Path, replacement: str | None) -> None:
    """Mark the term of this entry as retired, in favour of another if there is one."""
    yaml = YAML(typ="rt")
    entry = yaml.load(files.read(path))
    entry["deprecated"] = replacement or True
    _write(yaml, entry, path)


def _write(yaml: YAML, entry: Any, path: Path) -> None:
    text = io.StringIO()
    yaml.dump(entry, text)
    files.write(path, text.getvalue())
