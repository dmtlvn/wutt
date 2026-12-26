# 0001. Each design decision gets a short record in this folder

**Status:** superseded by [0030](0030-which-decisions-get-a-record.md), 2026-12-26

## Context

wutt's design lived in one long draft with several revisions. The reasons behind a decision were spread over the current text, the revision tables and the older drafts. Most of the code is written by AI agents, which start every session without that history and tend to reopen questions that were already settled.

## Decision

Each design decision gets a short record in `docs/adr/`. The records 0002 to 0016 were written from the design drafts of 30 October to 1 November 2026, and carry the date of the draft that settled them.

## Alternatives

- **Go on with one design draft.** Its reasons were spread over the text and its revisions, as described above.

## Consequences

- **Good:** Comments in the code refer to a record by number, such as "ADR 0008". wutt checks these pages for broken links and rejected names. The rules about reading order, highlighting and definitions are off here, because nobody reads the records in order.
- **Bad:** None was recorded. [0030](0030-which-decisions-get-a-record.md) names the costs that showed later.
- **Risks and follow-ups:** What wutt does today is documented in the user docs, not here.
- **Revisit if:** No condition was recorded.

## Notes

- **2026-12-23:** Accepted.
- **2026-12-26:** Superseded, because the test for a record became stricter and all records got one template. This text moved to the template, too. The earlier text is in commit `a4b946f`.
