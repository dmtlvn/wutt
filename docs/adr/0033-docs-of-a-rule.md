# 0033. A rule's documentation and tests live in its module

**Status:** accepted, 2026-11-01

## Context

Each rule needs documentation, for the person or the agent that gets its message, and tests. In the first prototype, the rules were described in a table that was written by hand, and it drifted away from what the code did.

## Decision

- **One rule is one module.** Its docstring is its documentation.
- **The examples in the docstring are its tests.** Each rule has at least one that must fail and one that must pass.
- **The rules reference is generated.** `wutt rule --all --format md` writes `docs/reference/rules.md`, and a test fails if the page isn't up to date.

## Alternatives

- **A reference page written by hand,** as in the prototype. Nothing forces it to follow the code.

## Consequences

- **Good:** An example in the documentation can't be wrong without a test failing. A project's own rules get the same with `wutt rule --test`.
- **Bad:** A docstring holds only small examples. Cases with several pages or several rules are in `tests/scenarios/`, as small sets of docs with the reports that wutt should give. So the tests of a rule are in two places.
- **Risks and follow-ups:** The text around the examples can still be wrong, because no test reads it. A change made by hand in `docs/reference/rules.md` is lost.
- **Revisit if:** the documentation of a rule needs something that a docstring can't hold, such as a picture.

## Notes

- **2026-12-26:** Split off from [record 0009](0009-every-question-is-a-rule.md), which held this decision since 2026-11-01.
