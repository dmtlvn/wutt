# 0007. Pages declare what to read first, as a graph without cycles

**Status:** accepted, 2026-11-01

## Context

Whether a term needs explaining depends on what the reader has read before. The docs have to say that somewhere. Many sets of docs start with an introduction and then branch.

## Decision

- **A page lists the pages that a reader should have read first,** under `requires` in its front matter. Pages that can't carry front matter are listed under `spine` in `wutt.yaml`. Both are merged.
- **These lists form a directed graph, and a cycle in it is an error.** If page A needs C and C needs A, nobody can read them in order.
- **Ordinary links form a second graph,** which may have any shape.
- **A page that requires nothing starts from zero:** it has to introduce every term it uses.

## Alternatives

- **Take the order from the links between pages.** Pages link back and forth, and that is fine, so the links don't say what comes first.
- **One ordered list of pages,** as in the first draft. It can't describe docs that branch.

## Consequences

- **Good:** A page deep in the order can use everything that the earlier pages explained, without links.
- **Bad:** Someone has to write the order down. A site generator has its own order in its navigation, so a project may keep the same order twice.
- **Risks and follow-ups:** Readers who come from a search engine don't follow the order, so a page meant for them should require nothing. Whether wutt can read the order from the navigation of MkDocs is open ([issue 12](https://github.com/dmtlvn/wutt/issues/12)). A cycle or an unused requirement that comes from `spine` is reported at the wrong place ([issue 43](https://github.com/dmtlvn/wutt/issues/43)).
- **Revisit if:** issue 12 is decided.

## Notes

- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md). The decision is the same. One open question became [issue 43](https://github.com/dmtlvn/wutt/issues/43). The earlier text is in commit `a4b946f`.
