# 0027. The JSON output gives places as lines and columns, not as offsets

**Status:** accepted, 2026-12-26

## Context

`wutt check --output-format json` is for programs, such as an editor that offers wutt's fixes. A fix used to give the `start` and `end` of the text to replace as offsets. They counted in the text as wutt reads it: without a byte-order mark, and with every line ending as one character ([0014](0014-exact-positions.md)). In a file with Windows line endings, a program that used them would have changed the wrong characters.

## Decision

- **An edit gives lines and columns,** where it starts and where it ends.
- **A column counts characters,** as `col` always has in wutt's messages.

## Alternatives

- **Keep the offsets and explain them.** Every program would have to repeat how wutt reads a file.
- **Offsets in the bytes of the file.** They are exact too, but most programs have the text at hand, not the bytes.

## Consequences

- **Good:** A place is the same whatever the line endings are, and editors use lines and columns anyway.
- **Bad:** The Language Server Protocol, which editors use, counts columns from 0 and in units of UTF-16. An editor plugin has to convert them.
- **Risks and follow-ups:** Programs that used the offsets had to change. The version of the output shows the difference ([0038](0038-version-of-the-json.md)).
- **Revisit if:** most programs that read the output are editor plugins, and each has to convert the columns.

## Notes

- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md) on the day of the decision, which is the same. The object with a version moved to [0038](0038-version-of-the-json.md). The earlier text is in commit `a4b946f`.
