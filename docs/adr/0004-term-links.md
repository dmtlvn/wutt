# 0004. Mark terms with ordinary links that carry IDs

**Status:** accepted, 2026-11-01

## Context

wutt has to know which words on a page mean which term. The first idea was a syntax of its own, `[term]` and `[!term]`. In Markdown, the first is already a reference link and the second is how GitHub writes alerts. A new dialect also needs support in every renderer and editor, and language models write it less reliably than a syntax they have seen often.

## Decision

Markup is an ordinary link whose destination names the term's ID:

- `[channel](def:mem_channel)` marks the one place that explains the term;
- `[channels](term:mem_channel)` marks a use, and points the reader to that place;
- `[channels](fwd:mem_channel)` marks a use whose explanation follows further down.

In HTML pages the same destinations work in `href`, and `<dfn data-term="...">` marks a definition.

A `term:` link counts as introducing the term, because the reader can follow it.

## Consequences

- Every Markdown parser reads the pages, and the link text stays readable everywhere.
- A viewer that doesn't know wutt can't follow the links. GitHub removes them and shows the text. A rendered copy has real links (see [0013](0013-rendering.md)).
- The wording and the ID can change independently, which makes renaming cheap.
- `fwd:` allows natural writing, where a term often appears a sentence before its explanation.
