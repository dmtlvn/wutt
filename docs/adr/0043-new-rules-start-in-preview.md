# 0043. A new question about the docs gets a new code and starts in preview

**Status:** accepted, 2026-11-01

## Context

Each rule has a code, such as O101. Projects use it to name the rule, in `wutt.yaml` and in the comments that silence a rule. New questions about the docs keep coming up, and each one becomes a rule ([0009](0009-every-question-is-a-rule.md)). A project that upgrades wutt hasn't asked any of them.

## Decision

- **A new rule starts in preview.** It runs only in projects that set `preview: true`.
- **It gets a code that no rule had before.** A code never changes its meaning. A rule that begins to judge something else is a new rule.

## Alternatives

- **Turn on new rules by default.** An upgrade would then change the results of projects that never asked the question.

## Consequences

- **Good:** A setting or a comment that names a rule still means the same after an upgrade.
- **Bad:** Few projects try a new rule, so its mistakes show late. A project has to turn on preview for all new rules at once.
- **Risks and follow-ups:** An old rule can still report more after an upgrade, because wutt reads more text. That happened when it began to read admonitions and tabs ([0022](0022-containers.md)). Nothing says yet when the default level of a rule may change.
- **Revisit if:** rules stay in preview for long because nobody tries them.

## Notes

- **2026-12-26:** Split off from [record 0009](0009-every-question-is-a-rule.md), which held this decision since 2026-11-01.
