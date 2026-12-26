# 0014. wutt works out source positions itself, on top of two standard parsers

**Status:** accepted, 2026-11-01

## Context

A report of a problem needs a line and a column, and a fix must change a few characters and nothing else. Most parsers report neither exactly.

## Decision

- **Markdown is parsed with `markdown-it-py`.** It gives lines for blocks but no positions inside them, so wutt aligns the parsed text with the source, character by character.
- **HTML is parsed with `html.parser` from Python's standard library.** It reports the position of every tag and every run of text.
- **Both produce the same page model:** blocks of visible text in which each character knows its place in the source.

## Alternatives

- **`lxml` for HTML,** as in the first draft. It reports the line of an element, but not the position of each tag and text.
- **Python-Markdown,** which MkDocs uses. It doesn't say where in the source a piece of text comes from ([0022](0022-containers.md)).

## Consequences

- **Good:** The same rules work on both formats, and a test checks that the same page in Markdown and in HTML gets the same diagnostics.
- **Bad:** The alignment is the most delicate code in wutt. It has fallbacks for source that doesn't line up, and those are the least tested part.
- **Risks and follow-ups:** wutt understands standard Markdown with tables, and the admonitions, tabs and HTML blocks in [0022](0022-containers.md). It doesn't see text that only another extension turns into prose. Why wutt reads HTML pages at all has no record yet ([issue 50](https://github.com/dmtlvn/wutt/issues/50)).
- **Revisit if:** `markdown-it-py` reports positions inside a block.

## Notes

- **2026-12-24:** wutt also reads admonitions, tabs and HTML blocks ([0022](0022-containers.md)).
- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md). The decision is the same. How files are read and written is in `wutt/files.py`. The earlier text is in commit `a4b946f`.
