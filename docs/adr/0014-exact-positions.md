# 0014. Parse with exact source positions

**Status:** accepted, 2026-11-01

## Context

A diagnostic needs a line and a column, and a fix must change a few characters and nothing else. Most parsers report neither exactly.

## Decision

- Markdown is parsed with `markdown-it-py`. It gives lines for blocks but no positions inside them, so wutt aligns the parsed text with the source, character by character.
- HTML is parsed with the standard library's `html.parser`, because it reports the position of every tag and every run of text. `lxml` doesn't.
- Both produce the same page model: blocks of visible text in which each character knows its place in the source.
- Files are read without a byte-order mark and with plain newlines, and written back with the ones they had.

## Consequences

- The same rules work on both formats, and a test checks that the same page in Markdown and HTML gets the same diagnostics.
- wutt understands standard Markdown with tables, and the containers in [ADR 0022](0022-containers.md). Text that only another extension turns into prose is invisible to it.
- The alignment is the most delicate code in wutt. It has fallbacks for source that doesn't line up, and those are the least tested part.
