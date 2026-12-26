# 0021. Codex gets the same hooks as Claude Code, through a thin adapter

**Status:** superseded by [0039](0039-one-adapter-per-agent.md), 2026-12-26

## Context

[ADR 0012](0012-agents.md) describes hooks for Claude Code. Codex has hooks too, and its events, input and exit codes follow Claude Code's closely. It differs in four ways:

- A file edit arrives as the text of a patch, and one patch can change, move and delete several files.
- If a hook after an edit exits with 2, Codex replaces the result of the edit with the hook's message. The agent could then believe that the edit failed.
- It has no variable for the project's folder, and runs a hook in the folder where the session started.
- It runs a project's hooks only after a person has approved them.

## Decision

- **What to report, and when to hold the agent, is decided once for all agents.** An adapter says only which files a tool call changed, how to pass a report on after an edit, and where the agent's skills are.
- **`wutt hook codex` reads the file names from the patch,** and checks each project once, however many of its files changed.
- **After an edit, Codex gets the report as additional context,** next to the result of the edit. The stop hook uses exit code 2, as in Claude Code.
- **`wutt init --agent codex` finds the project through Git,** with `git rev-parse --show-toplevel`, as Codex's documentation does. It says that the hooks still have to be approved, because until then nothing is checked and nothing says so.

## Alternatives

- **One command for all agents that guesses from the input.** It would save a word in the settings. But the inputs look so much alike that a change in either agent could make the guess wrong, silently.

## Consequences

- **Good:** The next agent with hooks needs only an adapter, if its hooks can pass on a message after an edit and hold the agent at the end.
- **Bad:** Codex edits files with its patch tool, and it also recognises that tool in a shell command. Other shell commands that wrote files went unnoticed, as in Claude Code, until [ADR 0023](0023-shell-edits.md).
- **Risks and follow-ups:** The adapter was tested with Codex 0.180.0 and a scripted model. How well the live models react to the reports hasn't been measured.
- **Revisit if:** No condition was recorded.

## Notes

- **2026-12-24:** Accepted.
- **2026-12-26:** Superseded, because [0039](0039-one-adapter-per-agent.md) describes the decision for all agents. The title and the labels of the consequences follow the template, and nothing else changed. The earlier text is in commit `a4b946f`.
