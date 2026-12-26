# 0031. A term entry has five fields, and only the name and the summary are required

**Status:** accepted, 2026-11-01

## Context

A term entry is the file that registers one term. People and agents write it, often in the middle of writing a page. Each project's glossary depends on its format, so a field is easy to add and hard to take away. The first design draft had 16 fields.

## Decision

An entry has these fields and no others:

- `name` and `summary`, which are required;
- `forms`, the other wordings that count as the term;
- `reject`, the wordings that must not be used for it;
- `deprecated`, for a term that is retired.

An unknown field is an error.

## Alternatives

These fields of the draft were dropped:

- **Terms that a definition builds on.** The text of the definition already names them, and wutt finds them there.
- **A status, such as "confirmed" or "hypothesis".** It mixed two things: how reliable a term is, and whether it is still in use. Only the second stayed, as `deprecated`.
- **The origin of a term, the reason why a form is rejected, and "see also" links.** They were dropped in the review of the draft. No reason was recorded.

## Consequences

- **Good:** One command with a name and a summary writes a complete entry.
- **Bad:** The reason for rejecting a name can only go in a YAML comment, which wutt doesn't show to anyone.
- **Risks and follow-ups:** The options of the term's own name can't be set ([issue 49](https://github.com/dmtlvn/wutt/issues/49)).
- **Revisit if:** many projects keep the same kind of information in comments.

## Notes

- **2026-12-26:** Split off from [record 0003](0003-one-file-per-term.md), which held this decision since 2026-11-01.
