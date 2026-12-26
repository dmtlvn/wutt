# 0030. Only decisions that are hard to reverse, or easy to reverse by mistake, get a record

**Status:** accepted, 2026-12-26

## Context

[Record 0001](0001-record-decisions.md) asked for a record of each design decision. After four days there were 29. A review of all of them on 2026-12-26 found that the test was too wide and the form too loose:

- Two records weren't about wutt's design: how to test, and which theme the docs site has.
- Seven held several decisions, so it wasn't clear which reason belonged to which.
- 18 had no section for the options that were rejected, and two of these named none at all.
- Seven had been updated without a dated note, and several statements no longer matched the code.

## Decision

- **A decision gets a record if it is expensive to reverse, or if a new reader would reverse it by mistake.** Everything else goes to the docs, the code, an issue or `CONTRIBUTING.md`.
- **All records have the same template.** It asks for at least one rejected option, for the costs, and for the condition under which to look at the decision again. What isn't known is named as unknown.
- **A record holds one decision.** If the decision changes, a new record replaces the old one, whose reasons stay readable.
- **The template and the rules are in one place,** `.claude/skills/adr/SKILL.md`. `tests/test_docs.py` checks the form of every record and its line in the index.

## Alternatives

- **Keep the old test,** "a choice that someone could reasonably have made differently". Nearly every choice passes it, also one that takes a line to change.
- **Use the template only for new records.** It is less work, but the maintainer wanted one form for all of them. The older ones would still lack the costs and the rejected options.

## Consequences

- **Good:** A reader finds the same questions answered in every record, and can judge from one file whether its reasons still hold.
- **Bad:** A small decision has no record. Its reason is in a comment, an issue or a pull request, where it is harder to find. A record takes longer to write.
- **Risks and follow-ups:** Moving the old records to the template changed their text. Each has a dated note that says what changed and where the earlier text is. The test sees only the form. Whether a reason is good takes a reader.
- **Revisit if:** people often look for the reason of a decision and find no record.

## Notes

- **2026-12-26:** Numbers 0016 and 0020 are no longer used. The [index](README.md) says where their text went.
