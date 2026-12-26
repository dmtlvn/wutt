# 0004. Terms are marked with ordinary links that carry IDs

**Status:** accepted, 2026-11-01

## Context

wutt has to know which words on a page mean which term. The words vary, and the name of a term may change later. People read the pages in many programs, and agents write a large part of them.

## Decision

The markup is an ordinary link whose destination names the term's ID:

- `[channel](def:mem_channel)` marks the one place that explains the term;
- `[channels](term:mem_channel)` marks a use, and points the reader to that place;
- `[channels](fwd:mem_channel)` marks a use whose explanation follows further down.

In HTML pages, the same destinations work in `href`, and `<dfn data-term="...">` marks a definition.

## Alternatives

- **A syntax of its own,** `[term]` and `[!term]`. In Markdown, the first is already a reference link, and the second is how GitHub writes alerts. Every renderer and editor would need support for it. Language models are also [less good at specialised languages](https://arxiv.org/abs/2410.03981), of which they have seen few examples.
- **Roles,** as in MyST, the Markdown of the documentation tool Sphinx: `` {term}`channels <mem_channel>` ``. They work in MyST and Sphinx only.
- **Directives,** such as `:term[channels]{id=mem_channel}`, and the spans of Pandoc. Neither is part of standard Markdown, so other programs show the markup to the reader.

## Consequences

- **Good:** Every Markdown parser reads the pages, and the text of a link is readable everywhere. The wording and the ID change independently, so a new name for a term changes no link. With `fwd:`, a term can appear a sentence before its explanation, as it often does in natural writing.
- **Bad:** A program that doesn't know wutt can't follow the links. GitHub removes them and shows the text. Links that work need a rendered copy ([0013](0013-rendering.md)) or the MkDocs plugin ([0017](0017-mkdocs-plugin.md)).
- **Risks and follow-ups:** A link checker may report the destinations as broken, and has to be told to skip them.
- **Revisit if:** a widely used Markdown standard gets a syntax for terms.

## Notes

- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md). The decision is the same. Roles, directives and spans under "Alternatives", and the risk with link checkers, come from the first draft, and the source about language models is new. When a link introduces a term moved to [0032](0032-what-introduces-a-term.md). The earlier text is in commit `a4b946f`.
