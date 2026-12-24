# 0020. Build wutt's own docs with MkDocs and its built-in theme

**Status:** accepted, 2026-12-24

## Context

GitHub shows wutt's term links as plain text, so wutt's own docs need a site to be readable. The site is also the only place where the wutt project uses its own MkDocs plugin. Building it for the first time exposed two bugs in how the plugin treats HTML pages.

Theme and generator were chosen in a bad year for both. The Material theme reaches its end of life in May 2027. Its successor, Zensical, runs no plugins.

## Decision

- **MkDocs with the plugin and the built-in `readthedocs` theme.** The theme shows all pages in a sidebar and comes with MkDocs, which the tests need anyway.
- **`tools/check.py` builds the site with `--strict`.** A broken link, a broken anchor or a page missing from the navigation fails a pull request.
- **GitHub Pages serves the docs of `main`,** not of the last release, because wutt is installed from `main` until it is on PyPI.

## Alternatives

- **Material.** It looks better, but we would have to replace it within months.
- **Zensical with `wutt render`.** It is maintained and looks like Material. But it would test `wutt render` instead of the plugin, and it is at version 0.1.

## Consequences

- Changing the theme later is one line in `mkdocs.yml`.
- The theme loads its syntax highlighting from a public CDN.
