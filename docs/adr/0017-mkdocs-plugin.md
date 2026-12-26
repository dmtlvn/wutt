# 0017. The MkDocs plugin changes the finished HTML, not the Markdown

**Status:** accepted, 2026-12-23

## Context

[Record 0013](0013-rendering.md) chose a rendered copy that any site generator can build. MkDocs users still have to run one more step, their edit links and live preview point at the copy, and the first real project wrote its own hook instead.

MkDocs itself is changing. Version 1.6 has had no feature release since 2024. MkDocs 2 is announced without plugins, two forks keep the plugin interface alive, and Zensical, by the authors of the Material theme, runs no MkDocs plugins.

## Decision

- **A small plugin comes with the wutt package.** It imports MkDocs only when MkDocs loads it, so wutt gets no new dependency.
- **It works on the HTML that MkDocs has made.** A `term:` link survives the conversion of the Markdown unchanged, so the plugin finds it wherever it came from: an admonition, a tab, a snippet or a macro. It finds the definitions there too, so every link that points to one has a target.
- **It doesn't run the rules.** `wutt check` does that, with its own output and exit code. The plugin warns only about what it can't render: a link to an unknown term, or an invalid entry.

## Alternatives

- **Change the Markdown before MkDocs reads it,** as the first draft planned. It needs wutt's own parser, which didn't know admonitions, tabs, snippets or macros.
- **Only `wutt render`.** It stays for every generator without such a plugin, but it keeps the extra step.

## Consequences

- **Good:** A MkDocs project needs one line in `mkdocs.yml`. The plugin needs only the settings and the glossary, so it adds little to a build.
- **Bad:** The plugin and `wutt render` are two implementations of the same idea, and their HTML differs a little. A link that wutt's parser skips works on a MkDocs site, but not in a rendered copy.
- **Risks and follow-ups:** The plugin interface of MkDocs may have no future. In `mkdocs serve --dirty`, a definition on a page that wasn't built again is unknown, so links to it lead to the glossary page.
- **Revisit if:** MkDocs drops plugins, or Zensical supports them.

## Notes

- **2026-12-24:** wutt's parser reads admonitions and tabs now ([0022](0022-containers.md)), but still no snippets or macros.
- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md). The decision is the same. The earlier text is in commit `a4b946f`.
