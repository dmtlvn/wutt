# 0022. wutt reads the text in admonitions, tabs and HTML blocks

**Status:** accepted, 2026-12-24

## Context

wutt parses standard Markdown. MkDocs adds admonitions, which are boxes for notes and warnings, and tabs. Their indented text is a code block in standard Markdown, and an HTML block is left as it is, so wutt skipped both without a word. On one large set of docs, that hid about 14% of the words. The [MkDocs plugin](0017-mkdocs-plugin.md) converts the links in these places, so a wrong term link could reach readers without ever being checked.

## Decision

- **wutt reads `!!!` and `???` admonitions, `===` tabs, and HTML elements with a `markdown` attribute.** They are always read, without a setting. The markers are so distinctive that other docs hardly contain them by accident.
- **An addition to the Markdown parser finds where such a container starts and ends,** and the parser goes on inside it. So everything inside keeps its exact position in the source, and containers can be nested.
- **Other HTML blocks go through the reader for HTML pages.** Fixes and `wutt render` write HTML there, although the page is Markdown.

## Alternatives

- **Use Python-Markdown, as MkDocs does.** It would know every extension that a project turns on. But it doesn't say where in the source a piece of text comes from, and wutt needs that for every message and fix.
- **Take the plugins that exist for the parser.** There is one for admonitions, but none for tabs or the `markdown` attribute, and the three have to nest in each other.

## Consequences

- **Good:** Term links and terms in these places are checked like all others.
- **Bad:** wutt has its own code for a syntax that others define and may change. Docs that use these containers got new diagnostics after the upgrade.
- **Risks and follow-ups:** A term link in the title of a tab doesn't work on a MkDocs site. An extension that wutt doesn't know, a macro or an included file can still add text that it never sees.
- **Revisit if:** the parser gets plugins for tabs and for the `markdown` attribute.

## Notes

- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md). The decision is the same. How titles count, and which links work in an HTML block, is in `wutt/parse/containers.py` and `wutt/facts.py`. The earlier text is in commit `a4b946f`.
