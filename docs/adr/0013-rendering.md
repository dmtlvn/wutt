# 0013. Render to standard Markdown and HTML

**Status:** accepted, 2026-11-01

## Context

`def:` and `term:` links mean nothing to a browser. Every site generator extends Markdown in its own way, and supporting each one is real work. wutt is a linter and shouldn't become a site generator.

## Decision

- `wutt render` writes a copy of the docs in which definitions are `<dfn>` elements, term links are ordinary links, and a generated page lists all terms. Any generator can build the copy.
- `term-style` is a project setting, not an option of the command. With `highlight`, a term link is only a visual mark, so it no longer introduces the term, and that changes what the rules report.
- Each run replaces the output folder. wutt refuses a folder it didn't write, and any folder that contains or overlaps the docs.

## Consequences

- A project needs one more step before its site build. The first real project wrote a hook for its generator instead. For MkDocs, [record 0017](0017-mkdocs-plugin.md) adds a plugin.
