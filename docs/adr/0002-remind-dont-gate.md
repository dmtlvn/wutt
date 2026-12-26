# 0002. wutt reports problems, and by default fails a check only on inconsistent data

**Status:** accepted, 2026-11-01

## Context

Whether a page explains something well enough depends on its reader, and a tool can't measure it. Two things go wrong when a check is too strict:

- People stop using it. Google, for example, [turns off an analyzer](https://doi.org/10.1145/3188720) once more than 10% of the reactions to its warnings are "not useful".
- An agent that has to pass a check may find a way around it, such as a vague definition, or a new name for a forbidden one.

## Decision

- **By default, only inconsistent data is an error:** a link to a term that doesn't exist, two definitions of one term, a cycle in the reading order ([0007](0007-reading-order.md)), an entry or a page setting that wutt can't read.
- **Everything about writing is a warning, or off.**
- **A project makes a rule mandatory** by raising it to `error`.
- **wutt doesn't decide who may change the glossary,** the project's list of terms. Each project does that, for example with `CODEOWNERS`.

## Alternatives

- **A strict gate.** In the first draft, each problem that someone chose to ignore needed a reason and counted against a budget, and a maintainer had to approve each new term in wutt. Required reasons and budgets lead to reasons that say nothing ([0010](0010-ignore-markers.md)), and GitHub can already ask for an approval.
- **A baseline file,** which lists the problems that existed before, so that only new ones fail. With these defaults, existing docs have almost no errors on the first run, so there is nothing to list.

## Consequences

- **Good:** A project with existing docs can start at once. An agent can finish while warnings remain, and it sees each of them once, after the edit.
- **Bad:** A definition that exists but explains nothing passes. Only a review can catch it.
- **Risks and follow-ups:** In a project that raises no rule, nobody has to react to a warning about the writing.
- **Revisit if:** most projects raise the same rules to `error`.

## Notes

- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md). The decision is the same. The source in "Context" is new, and so is the baseline file under "Alternatives". Who may change the glossary comes from [0003](0003-one-file-per-term.md). The earlier text is in commit `a4b946f`.
