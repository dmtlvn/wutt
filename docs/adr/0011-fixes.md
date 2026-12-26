# 0011. wutt fixes only what has one right answer

**Status:** accepted, 2026-11-01

## Context

It is easier to prove that something is wrong than to know the right repair. A term without an explanation can be defined, linked, announced, or left to an earlier page, and only the writer knows which one is right.

## Decision

A fix exists only where a rule that is on leaves exactly one answer. There are two kinds:

- a **safe** fix changes markup, never the words that a reader sees. It runs with `--fix`;
- an **unsafe** fix changes words, and can be wrong. It runs only with `--fix --unsafe-fixes`.

Every other rule lists the possible repairs and changes nothing. Commands such as `wutt term rename` aren't fixes, because someone asks for exactly that change.

## Alternatives

- **Also fix problems with several answers, with the most likely one.** The first draft did that in two places. It turned the first use of a term into a link, although an explanation may be better. And it replaced rejected wordings as a safe fix, although the match can be a false alarm and the new words may not fit the grammar.

## Consequences

- **Good:** `wutt check --fix` can run without supervision.
- **Bad:** Only 7 of the 36 rules have a fix, and 2 of those are unsafe. For everything else, a person or an agent has to choose.
- **Risks and follow-ups:** One fix can make another possible, so wutt repeats until nothing is left, up to ten rounds. The fixes of two rules can undo each other if a project sets them so ([issue 48](https://github.com/dmtlvn/wutt/issues/48)).
- **Revisit if:** people often repair the same problem in the same way by hand.

## Notes

- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md). The decision is the same. New: the alternative, which comes from the first draft, and the cost. One open question became [issue 48](https://github.com/dmtlvn/wutt/issues/48). The other is answered: if two fixes change the same text, the one that starts first wins. That paths on the command line limit the fixes is in [Commands](../reference/cli.md#wutt-check). The earlier text is in commit `a4b946f`.
