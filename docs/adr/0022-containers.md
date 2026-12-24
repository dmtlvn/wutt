# 0022. Read admonitions, tabs and HTML blocks in place

**Status:** accepted, 2026-12-24

## Context

wutt parses standard Markdown. The indented body of a MkDocs admonition or content tab is a code block there, and an HTML block is left as it is, so wutt skipped both without a word. On one large set of docs, that hid about 14% of the words. The [MkDocs plugin](0017-mkdocs-plugin.md) converts the links in these places, so a wrong term link could reach readers without ever being checked.

## Decision

- **A small rule in the Markdown parser finds where a container starts and ends,** and the parser goes on inside it. This way, everything inside keeps its exact position in the source, and lists, code blocks and other containers can be nested.
- **It knows `!!!` and `???` admonitions, `===` tabs, and HTML elements with a `markdown` attribute.** They are always read, without a setting. The markers are so distinctive that other docs hardly contain them by accident.
- **The title of an admonition or a tab counts as a heading,** but doesn't start a section. A reader sees it as one, and a term link in the title of a tab doesn't work on the site.
- **Other HTML blocks go through the reader for HTML pages.** Fixes and `wutt render` write HTML there, even though the page is Markdown.
- **A link in an HTML block may name the finished page,** such as `memory.html` for `memory.md`, because site generators convert only the links in Markdown.

## Alternatives

- **Use Python-Markdown, as MkDocs does.** It would know every extension that a project turns on. But it doesn't say where in the source a piece of text comes from, and wutt needs that for every message and fix.
- **Take the plugins that exist for the parser.** There is one for admonitions, but none for tabs or the `markdown` attribute, and the three have to nest in each other.

## Consequences

- Docs that use these containers may get new diagnostics after an upgrade.
- An extension wutt doesn't know, a macro or an included file can still add text that it never sees.
