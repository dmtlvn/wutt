# 0036. Except for plugins, wutt runs no code that comes with the docs

**Status:** accepted, 2026-12-23

## Context

wutt runs on files that somebody else may have written, such as the docs in a pull request or in a repository that someone has just cloned. The [hooks](0012-agents.md) of an agent run it without anyone typing a command.

Before version 0.9.0, the tool kept parsed pages in `.wutt/cache` with `pickle`, a Python format that runs code when a file is loaded. A repository could carry such a file, and an ordinary `wutt check` would have run it.

## Decision

- **The cache holds only JSON,** which can't run code.
- **Pages, term entries and `wutt.yaml` are read as data.**
- **Plugins are the one exception.** They are Python files or packages with a project's own rules. wutt runs only those that `wutt.yaml` names, where a reviewer can see them ([0029](0029-rules-from-packages.md)).

## Alternatives

- **Keep `pickle`.** It stores a parsed page without extra work, but loading a file that somebody else wrote can run their code.
- **No plugins.** wutt would then never run a project's code, but a project couldn't ask questions of its own about its docs ([0009](0009-every-question-is-a-rule.md)).

## Consequences

- **Good:** In a project without plugins, the command `wutt` runs no code from the repository.
- **Bad:** Whatever wutt wants to keep between two runs has to be turned into JSON first. That is one reason why it doesn't keep parsed pages ([0037](0037-no-page-cache.md)).
- **Risks and follow-ups:** Every command that reads the docs runs the plugins, and so do the hooks. Whoever checks an unknown repository has to look at `plugins` first, as `SECURITY.md` says. With `python -m wutt`, Python looks for modules in the current folder first, before wutt can do anything about it, so the promise holds only for the command `wutt`.
- **Revisit if:** people need to check docs that they don't trust together with their plugins.

## Notes

- **2026-12-26:** Split off from [record 0015](0015-local-and-fast.md), and completed with what `SECURITY.md` says since 2026-12-25.
- **2026-12-26:** Since [record 0044](0044-registered-plugins.md), it is no longer enough that `wutt.yaml` names a plugin file. The user has to register it on the computer, too. So nobody has to look at `plugins` before running wutt in an unknown repository.
