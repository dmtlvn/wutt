# 0026. When wutt fails, say so and hold nobody

**Status:** accepted, 2026-12-26

## Context

A rule can raise an exception, above all one that a project wrote itself, and wutt can have bugs. Python then ends with exit code 1. For `wutt check`, that code means that the docs have errors. For a hook, it means nothing: only exit code 2 reaches the agent, so the agent went on, and could finish, as if the docs were clean. Nobody heard that there had been no check.

## Decision

- **A rule that fails stops the whole check.** `wutt check` names the rule and the line, and ends with exit code 2, which already means that wutt couldn't run.
- **After an edit, the agent hears that its change wasn't checked.** If the cause is a rule or a setting, it hears so each time, because it may be able to repair that. If the cause is wutt itself, once per session is enough.
- **When the agent stops, the user hears it, and the agent isn't held.** It often can't repair the cause, and [ADR 0002](0002-remind-dont-gate.md) makes wutt a reminder, not a gate.
- **It is no failure if wutt can't write to `.wutt/cache`,** the folder where it notes which session changed the docs and what each has heard. wutt checks the docs as usual. Without its notes, it can't tell whose errors are left when an agent stops, so it holds nobody, and tells the user about them.

## Alternatives

- **Leave out the rule that fails, and report the rest.** More problems would show, but the check could then pass because a rule failed.
- **Hold the agent until the check works.** An agent that can't repair wutt would then never finish.

## Consequences

- One broken rule hides the reports of all the others until somebody repairs it.
- CI fails with exit code 2 if a rule fails, as it should.
