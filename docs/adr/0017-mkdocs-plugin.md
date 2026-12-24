# 0017. Resolve term links in the HTML that MkDocs makes

**Status:** accepted, 2026-12-23

## Context

[Record 0013](0013-rendering.md) chose a rendered copy that any site generator can build. MkDocs users still have to run one more step, their edit links and live preview point at the copy, and the first real project wrote its own hook instead.

MkDocs itself is changing. Version 1.6 has had no feature release since 2024. MkDocs 2 is announced without plugins, two forks keep the plugin interface alive, and Zensical, by the authors of the Material theme, runs no MkDocs plugins.

## Decision

- **A small plugin, inside the wutt package.** It registers through an entry point and imports MkDocs only when MkDocs loads it, so wutt gets no new dependency.
- **It works on the finished HTML, not on the Markdown.** A `term:` link survives MkDocs' Markdown conversion unchanged, so the plugin finds it wherever it came from: an admonition, a tab, a snippet or a macro. Rewriting the Markdown would have needed wutt's own parser, which skips all of those.
- **It finds the definitions in the HTML too.** An anchor then exists for every link that points to one.
- **It doesn't run the rules.** `wutt check` does that, with its own output and exit code. The plugin warns only about what it can't render: a link to an unknown term and an invalid entry.
- **`wutt render` stays** for every generator without such a plugin.

## Consequences

- The plugin needs only the settings and the glossary, not the facts, so it adds little to a build.
- The plugin and `wutt render` are two implementations of the same idea, and their HTML differs a little.
- A link that wutt's parser skips works on a MkDocs site, but not in a rendered copy.
- In `mkdocs serve --dirty`, a definition on a page that wasn't rebuilt is unknown, so links to it lead to the glossary page.
