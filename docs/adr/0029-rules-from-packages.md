# 0029. Rules from a package run only if the settings name it

**Status:** accepted, 2026-12-26

## Context

A team with several sets of docs can put its own rules in a Python package. The package lists them under an entry point, a name that Python lets other programs look up, and wutt finds them there.

wutt did so only in projects that also listed a plugin file, a file with rules of their own. There it ran the rules of every installed package, and elsewhere it ran none and said nothing. The docs promised that installing the package was enough.

## Decision

- **`plugins` in `wutt.yaml` names packages as well as files.** Something with a slash or that ends in `.py` is a file, and anything else is the name of a package, as pip knows it.
- **wutt runs the rules of the packages that are named, and of no others.**
- **A package that isn't installed, or that has no rules, is an error.** Otherwise a check would pass because rules were missing.

## Alternatives

- **Run the rules of every installed package.** pytest works like this. But then the result depends on what else is installed, so CI and a laptop could disagree, and code would run that nobody can see in `wutt.yaml` ([0036](0036-no-code-from-the-docs.md)).
- **A setting of its own for packages.** It would be a second place to look for code that runs.

## Consequences

- **Good:** `wutt.yaml` shows where all the rules of a project come from.
- **Bad:** Installing a package isn't enough, so a team has to name it in each project. A project that relied on a package next to a plugin file has to add its name.
- **Risks and follow-ups:** A plugin file next to `wutt.yaml` has to end in `.py`. With any other ending, wutt takes it for a package, and says that no such package is installed.
- **Revisit if:** projects often install a package with rules and forget to name it.

## Notes

- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md) on the day of the decision, which is the same. The earlier text is in commit `a4b946f`.
- **2026-12-26:** Since [record 0044](0044-registered-plugins.md), a plugin file also has to be registered on the computer. For a package, this decision stays as it is. A plugin with several files can now be a folder.
