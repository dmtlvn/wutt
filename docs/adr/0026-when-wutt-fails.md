# 0026. When wutt fails, it says so and holds nobody

**Status:** accepted, 2026-12-26

## Context

A rule can raise an exception, above all one that a project wrote itself, and wutt can have bugs. Python then ends with exit code 1. For `wutt check`, that code means that the docs have errors. For a hook, it means nothing: only exit code 2 reaches the agent, so the agent went on, and could finish, as if the docs were clean. Nobody heard that there had been no check.

## Decision

- **A rule that fails stops the whole check.** `wutt check` names the rule and the line, and ends with exit code 2, which already means that wutt couldn't run.
- **After an edit, the agent hears that its change wasn't checked.** If the cause is a rule or a setting, it hears so each time, because it may be able to repair that. If the cause is wutt itself, once per session is enough.
- **When the agent stops, the user hears it, and wutt doesn't hold the agent,** which means that it lets the agent finish. The agent often can't repair the cause, and wutt is a reminder, not a gate ([0002](0002-remind-dont-gate.md)).
- **It is no failure if wutt can't write to `.wutt/cache`,** the folder where it notes which session changed the docs and what each has heard. wutt checks the docs as usual. Without its notes, it can't tell whose errors are left when an agent stops, so it holds nobody, and tells the user about them.

## Alternatives

- **Leave out the rule that fails, and report the rest.** More problems would show, but the check could then pass because a rule failed.
- **Hold the agent until the check works.** An agent that can't repair wutt would then never finish.

## Consequences

- **Good:** A check that didn't happen never looks like one that passed. CI fails with exit code 2 if a rule fails.
- **Bad:** One broken rule hides the reports of all the others until somebody repairs it.
- **Risks and follow-ups:** While wutt is broken, an agent can finish with errors in the docs. Only the message to the user and CI are left to catch them.
- **Revisit if:** agents often finish with errors in the docs because nobody acted on the message.

## Notes

- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md) on the day of the decision, which is the same. The earlier text is in the history of this file, up to [pull request 42](https://github.com/dmtlvn/wutt/pull/42).
