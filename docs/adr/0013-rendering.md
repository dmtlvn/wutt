# 0013. wutt renders a standard copy of the docs for any site generator

**Status:** accepted, 2026-11-01

## Context

`def:` and `term:` links mean nothing to a browser, so a site needs them as ordinary links. Site generators read Markdown, but each one is extended in its own way.

## Decision

`wutt render` writes a copy of the docs in which definitions are `<dfn>` elements, term links are ordinary links, and a generated page lists all terms. Any site generator can build the copy. For MkDocs, there is also a plugin ([0017](0017-mkdocs-plugin.md)).

## Alternatives

- **A plugin for each site generator.** The first draft planned them for MkDocs, mdBook, remark and Sphinx. Each one is work to write and to keep up with its generator.
- **Let wutt build the site.** It is a linter, and there are enough site generators.

## Consequences

- **Good:** It works with generators that wutt doesn't know.
- **Bad:** A project needs one more step before it builds its site, and edit links and live previews lead to the copy. The first real project wrote a hook for its generator instead.
- **Risks and follow-ups:** The command is unstable ([0034](0034-what-may-change.md)).
- **Revisit if:** many people ask for a plugin for one other generator.

## Notes

- **2026-12-23:** The plugin for MkDocs was added ([0017](0017-mkdocs-plugin.md)).
- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md). The decision is the same. What the setting `term-style` changes moved to [0032](0032-what-introduces-a-term.md). Which folders the command refuses to replace is in [Commands](../reference/cli.md#wutt-render). The earlier text is in commit `a4b946f`.
