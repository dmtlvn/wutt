# 0038. The output for programs is an object with a version

**Status:** accepted, 2026-12-26

## Context

`wutt check --output-format json` and `wutt export json` are for programs, such as an editor. `wutt check` used to print a plain list of diagnostics. A list has no room for a version, or for anything about the check as a whole: an empty list could mean clean docs, or a folder without pages.

## Decision

- **The output is an object** with a `version`. That of `wutt check` also has the number of pages and terms, and the diagnostics.
- **The version goes up when something is removed or changes its meaning.** An addition doesn't change it, so programs should ignore keys that they don't know.

## Alternatives

- **Keep the list, and offer the object next to it for a while.** wutt was young, and few programs could depend on the list, so it changed at once.
- **SARIF,** a standard format for the results of such tools. It may come as a format of its own if someone needs it.

## Consequences

- **Good:** A program can tell whether it understands the output, and whether wutt has looked at any pages.
- **Bad:** Every program that read the list had to change.
- **Risks and follow-ups:** The version helps only programs that check it.
- **Revisit if:** programs ask for SARIF.

## Notes

- **2026-12-26:** Split off from [record 0027](0027-json-output.md) on the day of the decision.
