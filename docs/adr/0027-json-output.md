# 0027. Give places as lines and columns in the JSON, and a version

**Status:** accepted, 2026-12-26

## Context

`wutt check --output-format json` is for programs, such as an editor that offers wutt's fixes. It was a plain list, and a fix gave the `start` and `end` of the text to replace as offsets.

These offsets counted in the text as wutt reads it: without a byte-order mark, and with every line ending as one character ([ADR 0014](0014-exact-positions.md)). In a file with Windows line endings, a program that used them would have changed the wrong characters. A list also has no room for a version, or for anything about the check as a whole. An empty list could mean clean docs or a folder without pages.

## Decision

- **An edit gives lines and columns,** where it starts and where it ends. They are the same whatever the line endings are, and editors use them anyway.
- **A column counts characters,** as `col` always has in wutt's messages.
- **The output is an object** with a `version`, the number of pages and terms, and the diagnostics.
- **The version goes up when something is removed or changes its meaning.** Additions don't change it, so programs should ignore keys they don't know.
- **It changes now, without a transition,** while wutt is young and few programs can depend on the old form.

## Alternatives

- **Keep the offsets and explain them.** Every program would have to repeat how wutt reads a file.
- **Offsets in the bytes of the file.** They are exact too, but most programs have the text at hand, not the bytes.
- **SARIF,** a standard format for the results of such tools. It may come as a format of its own, if someone needs it.

## Consequences

- A program that reads the old list has to change.
- The Language Server Protocol, which editors use, counts columns from 0 and in units of UTF-16. An editor plugin has to convert them.
