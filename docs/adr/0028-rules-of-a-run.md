# 0028. Give each run a set of rules of its own

**Status:** accepted, 2026-12-26

## Context

Every rule used to be registered in one table for the whole process, as soon as Python ran its module. That fits a command that checks one project. But a hook may check several: an agent can change two projects, or two worktrees of one, with a single patch, and a session answers for all of them when it stops. The rules of the first project then also ran on the second.

The table also made it hard to tell two cases apart: a plugin, which is a project's own file of rules, that was loaded again, and a rule that took the code of another. The first is normal, because `wutt check --fix` loads the project again after it has applied fixes.

## Decision

- **`@rule` only describes a class.** It registers nothing.
- **Loading a project makes a `RuleSet`,** an object that holds the built-in rules and those of the project, and nothing else. It is part of the [facts](0008-facts-and-rules.md), so everything that needs the rules finds them there.
- **Two different rules with the same code or name are an error,** also if one of them is built in.
- **A plugin file runs once in a process, and again only after it changed.** Python runs the modules that a plugin imports only once. If the file ran for each check, the rules in those modules would be missing from the second.

## Alternatives

- **Empty the table before each project.** It is a smaller change, but the rules in imported modules would be missing from then on.
- **Check each project in a process of its own.** It would separate the projects completely, but each process takes about 0.2 seconds to start, and the hook runs after every edit.

## Consequences

- Tests no longer have to clean up after a plugin.
- Two projects whose plugins import different modules of the same name still share the first one, because Python does. A rule that a plugin imports by its own name, as in `from my_rules import MyRule`, is found in any case.
