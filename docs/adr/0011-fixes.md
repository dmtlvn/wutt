# 0011. Fix only what has one right answer

**Status:** accepted, 2026-11-01

## Context

Proving that something is wrong is easier than knowing the right repair. An undefined term can be defined, linked, announced or inherited, and only the writer knows which one is right.

## Decision

A fix exists only where an enabled rule leaves exactly one answer. There are two kinds:

- a **safe** fix changes markup, never the words a reader sees, and runs with `--fix`;
- an **unsafe** fix changes words and can be wrong. It runs only with `--fix --unsafe-fixes`.

Every other rule lists the ways out and changes nothing. Refactorings such as `wutt term rename` are commands of their own, not fixes.

## Consequences

- `wutt check --fix` can run without supervision.
- One fix can make another possible, so wutt repeats until nothing is left, up to ten rounds.
- Paths on the command line limit what is fixed, as well as what is reported.

## Open questions

- When two rules want to change the same text, the first one applied wins, in no defined order.
- H101 per section and H103 per page contradict each other, and their fixes undo each other. Should the configuration reject that combination?
