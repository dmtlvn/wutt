# 0006. Forms may be regular expressions, and wutt tests them and limits their time

**Status:** accepted, 2026-11-01

## Context

One wrong name comes in many spellings: "IO queue", "I/O queue", "IO-queue". A regular expression covers them all, and an agent will write one sooner or later. A careless one matches too much, matches nothing, or takes exponential time.

## Decision

A form, which is a wording that counts as a term, may be a regular expression. So may a wording that must not be used for the term. Whether to use them is up to each project. wutt makes them safe to use:

- a pattern matches whole words only, unless it sets `raw`;
- a pattern that doesn't compile, or that matches the empty string, is an error;
- matching has a time limit for each paragraph, 50 milliseconds by default. A pattern that passes it is reported as an error and skipped there;
- `examples` and `counterexamples` are tests that run on every check;
- a pattern that matches a form of another term is an error.

## Alternatives

- **Forbid them.** The terms with many spellings would need long lists.
- **An engine that guarantees linear time,** which would need no time limit. Such engines have no lookarounds, a way to say what may stand next to a match. wutt needs them to match whole words only, and agents use them in their patterns.

## Consequences

- **Good:** One pattern covers all spellings of a wrong name. A project that uses only plain wordings, as the first one does, never meets any of this.
- **Bad:** The time limit makes a result depend on the computer: a slow pattern can stay below the limit on a laptop and pass it in CI. This is an exception to "the same docs give the same result" ([0015](0015-local-and-fast.md)). wutt also depends on the library `regex`, because Python's own has no time limit.
- **Risks and follow-ups:** A pattern can pass its own tests and still match a wrong word in the docs.
- **Revisit if:** an engine with linear time gets lookarounds, or results often differ because of the time limit.

## Notes

- **2026-12-23:** Confirmed by the maintainer: whether to use regular expressions is up to each project.
- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md). The maintainer confirmed the time limit. New: its cost, which the old text left out. The earlier text is in commit `a4b946f`.
- **2026-12-27:** The time limit covers only matching. A review showed that a pattern of a hundred characters can take gigabytes before that, while it is compiled, if its repeat counts, the numbers in braces, multiply as in `(?:a{99}){99}`. A pattern that calls itself, such as `(?R)`, did the same on an empty text. Both are now errors, too. The decision is the same.
- **2026-12-27:** The time limit for each paragraph has no effect on the sum: 100 slow patterns and 300 paragraphs took 25 minutes, in every hook. All patterns together may now take 5 seconds beyond what ordinary ones need, which wutt puts at 0.2 microseconds for each character. After that, wutt no longer uses the patterns that took part of it, and G104 says so. A glossary of ordinary patterns doesn't come near this limit, however large the docs are.
