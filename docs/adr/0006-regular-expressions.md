# 0006. Allow regular expressions, with guard rails

**Status:** accepted, 2026-11-01; confirmed 2026-12-23

## Context

One wrong name comes in many spellings: "IO queue", "I/O queue", "IO-queue". Listing them all is tedious, and an agent will write a regular expression sooner or later. A careless one matches too much, matches nothing, or takes exponential time.

## Decision

A form or a rejected form may be a regular expression. Whether to use them is up to each project. wutt makes them safe instead of forbidding them:

- a pattern is wrapped in word boundaries, unless it sets `raw`;
- a pattern that doesn't compile, or that matches the empty string, is an error;
- matching has a time limit for each paragraph, and a pattern that hits it is reported and skipped there;
- `examples` and `counterexamples` are tests that run on every check;
- a pattern that matches a form of another term is an error.

## Consequences

- wutt depends on the `regex` library, because the standard library has no time limit. Engines that guarantee linear time were rejected, because they lack lookarounds.
- A project that uses only plain wordings, as the first one does, never meets any of this.
