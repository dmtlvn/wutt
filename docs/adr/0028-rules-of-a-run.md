# 0028. Each run has a set of rules of its own

**Status:** accepted, 2026-12-26

## Context

Every rule used to be registered in one table for the whole process, as soon as Python ran its module. That fits a command that checks one project. But a hook may check several: an agent can change two projects, or two worktrees of one, with a single patch, and a session answers for all of them when it stops. The rules of the first project then also ran on the second.

The table also made it hard to tell two cases apart: a plugin, which is a project's own file of rules, that was loaded again, and a rule that took the code of another, such as O101. The first is normal, because `wutt check --fix` loads the project again after it has applied fixes.

## Decision

- **Loading a project makes a `RuleSet`,** an object that holds the built-in rules and those of the project, and nothing else. It is part of the [facts](0008-facts-and-rules.md), so everything that needs the rules finds them there.
- **`@rule` doesn't decide which rules run.** It describes a class and notes that the class exists, so that wutt finds the rules in the modules that a plugin imports.
- **Two different rules with the same code or name are an error,** also if one of them is built in.
- **The plugins of a project run once in a process,** and again only after one has changed. Before the plugins of another project run, Python forgets the project's own modules that the last ones brought in, because two worktrees can each have a version of the same module.

## Alternatives

- **Empty the table before each project.** It is a smaller change, but Python runs a module only once, so the rules in imported modules would be missing from then on.
- **Check each project in a process of its own.** It would separate the projects completely, but each process takes about 0.2 seconds to start, and the hook runs after every edit.

## Consequences

- **Good:** A project gets exactly its own rules. Tests no longer have to clean up after a plugin.
- **Bad:** wutt has to change which modules Python remembers, which is hard to get right. `wutt/plugins.py` explains how.
- **Risks and follow-ups:** A rule that imports a module only while it checks gets the version of the project whose plugins ran last. wutt checks each project right after loading it, so that is the right one. A plugin file that another plugin imports runs twice, so it shouldn't do anything that must happen only once.
- **Revisit if:** a process of its own for each project becomes cheap enough for a hook.

## Notes

- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md) on the day of the decision, which is the same. Corrected: the old text said that `@rule` registers nothing. Which modules Python forgets, and that a class which Python made twice is one rule, is in `wutt/plugins.py`. The earlier text is in the history of this file, up to [pull request 40](https://github.com/dmtlvn/wutt/pull/40).
