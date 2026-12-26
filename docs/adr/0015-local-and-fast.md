# 0015. wutt uses no network and no language model, so the same docs give the same result

**Status:** accepted, 2026-11-01

## Context

wutt runs in CI, and after every edit that an agent makes in the docs. People learn to ignore a check that sometimes gives a different answer, and they remove a slow one.

## Decision

wutt makes no network calls and asks no language model. The same version of wutt, with the same versions of its libraries, gives the same result for the same docs.

The exception is a time limit: a regular expression in the glossary may take only so long ([0006](0006-regular-expressions.md)). A slow pattern can stay below the limit on one computer and pass it on another. wutt then reports the pattern as an error, so the difference shows.

## Alternatives

- **A language model as part of the check.** It could judge whether an explanation is good, but its answer can change from one run to the next. wutt asks the agent instead, which is a language model anyway ([0024](0024-finding-terms.md)).

## Consequences

- **Good:** A result from CI can be repeated on any computer. wutt works offline, and the docs stay where they are.
- **Bad:** wutt can't judge whether an explanation is good, and doesn't see terms that nobody registered.
- **Risks and follow-ups:** A project's own rules can do what they like, also give a different answer each time.
- **Revisit if:** a language model can run locally, fast enough for a hook, and always gives the same answer.

## Notes

- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md). The decision is the same. New: the exception for the time limit and the versions of the libraries, which the old text left out. That the cache can't run code moved to [0036](0036-no-code-from-the-docs.md), and that there is no page cache to [0037](0037-no-page-cache.md). The earlier text is in commit `a4b946f`.
