# 0007. Declare the reading order as a graph of its own

**Status:** accepted, 2026-11-01

## Context

Whether a term needs explaining depends on what the reader has read before. Links can't tell: pages link back and forth freely, and that is fine. A single ordered list of pages is too rigid, because many doc sets branch after an introduction.

## Decision

- A page lists the pages a reader should have read first, under `requires` in its front matter. Pages that can't carry front matter are listed under `spine` in `wutt.yaml`. Both are merged.
- These lists form a directed graph, and a cycle in it is an error. If page A needs C and C needs A, nobody can read them in order.
- Ordinary links form a second graph, which may have any shape.
- A page that requires nothing starts from zero: it has to introduce every term it uses.

## Consequences

- A page deep in the order can use everything the earlier pages explained, without links.
- Readers who arrive from a search engine don't follow the order. A page meant for them should require nothing.
- A site generator has its own page order in its navigation, so a project may have to keep the same order twice. A plugin for the generator could read it from there.

## Open questions

- An edge from the `spine` setting is reported at line 1 of the page by O105 and O107, but at its line in `wutt.yaml` by O106.
