# 0002. Remind, don't gate

**Status:** accepted, 2026-11-01

## Context

There is no single correct way to write English. Whether a page explains something well enough happens in the reader's head, and a tool can't measure it. Linters that report too much get switched off. Agents have a different failure: given a check that must pass, they find a way to pass it, for example with a vague definition or a new name for a forbidden one.

An early draft had a strict gate: a budget for suppressions, required reasons, and an approval workflow for new terms.

## Decision

wutt points out likely mistakes and leaves the verdict to the maintainers.

- By default, only inconsistent data is an error: a link to a term that doesn't exist, two definitions of one term, a cycle in the reading order, an entry wutt can't read.
- Everything about writing is a warning or off.
- A project makes a rule mandatory by raising it to `error`.

## Consequences

- An existing set of docs has almost no errors on the first run, so adoption needs no baseline file.
- With the defaults, an agent can finish while warnings remain. The post-edit hook still shows each warning once.
- A definition that exists but explains nothing passes. Review has to catch it.
