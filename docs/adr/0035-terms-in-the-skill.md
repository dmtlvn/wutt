# 0035. The skill prints the project's terms when it loads, and holds no copy of them

**Status:** accepted, 2026-11-01

## Context

The [hooks](0012-agents.md) tell an agent about a problem after it has written something. To use the project's names from the start, the agent has to know them before it writes. A skill can do that: a file with instructions that an agent loads when a task calls for them. But the glossary changes often, and the file doesn't change by itself.

## Decision

The skill has two parts:

- **The conventions** are the same in every project. They are text in the file.
- **The part about the project** is the output of `wutt skill context`, a command that runs each time the skill loads. It prints the terms, the names to avoid, and the rules that are mandatory.

## Alternatives

- **Copy the terms into the file.** The copy would be out of date after the first new term.
- **Leave it to the hooks.** The agent would learn a name only after it has used a wrong one.

## Consequences

- **Good:** The agent sees the glossary as it is at that moment.
- **Bad:** Loading the skill is the agent's choice. In a test, a small edit didn't make it load, so the first report of a hook names the skill. An agent that doesn't run commands in a skill sees the command instead of the terms, and has to run it itself.
- **Risks and follow-ups:** If the command failed, Claude Code wouldn't load the skill at all, so `wutt skill context` always ends with exit code 0. With more than 100 terms, it leaves out the summaries to keep the list short.
- **Revisit if:** glossaries become too long to be read at the start of each task.

## Notes

- **2026-12-26:** Split off from [record 0012](0012-agents.md), which held this decision since 2026-11-01. What the skill allows an agent to run without asking is in [Working with agents](../working-with-agents.md#the-skill).
