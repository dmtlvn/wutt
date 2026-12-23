# 0001. Record decisions in this folder

**Status:** accepted, 2026-12-23

## Context

wutt's design lived in one long draft with several revisions. The reasons behind a decision were spread over the current text, the revision tables and the older drafts. Most of the code is written by AI agents, which start every session without that history and tend to reopen questions that were already settled.

## Decision

Each design decision gets a short record in `docs/adr/`. The records 0002 to 0016 were written from the design drafts of 30 October to 1 November 2026, and carry the date of the draft that settled them.

## Consequences

- Code comments refer to a record by number, such as "ADR 0008".
- wutt checks these pages for broken links and rejected names. The rules about reading order, highlighting and definitions are off here, because nobody reads the records in order.
- What wutt does today is documented in the user docs, not here.
