# 0010. Make ignore markers cheap, but always visible

**Status:** accepted, 2026-11-01

## Context

Detection makes mistakes, and a rule is sometimes wrong about one sentence. If silencing it is hard, people and agents rephrase good text or switch the rule off. If silencing is invisible, it hides real problems. An early draft required a reason for each marker and set a budget. That produces filler reasons, not better decisions.

## Decision

- An HTML comment exempts the next block, a range of blocks, or only one phrase, from all rules or from the ones it names. Front matter can exempt a whole page.
- No reason is required. Anything after `--` is a free comment.
- `wutt ignores` lists every marker with the text it covers, for a second look in review.
- A marker that silences nothing is reported (I101), and so is one that names a rule that doesn't exist (I103).
- There is no baseline file and no budget.

## Consequences

- An agent can silence a rule in seconds. Review is what keeps that honest.
- wutt doesn't judge a marker whose rules are all off, so switching a rule off doesn't make `--fix` delete its markers.

## Open questions

- An `ignore-start` without an `ignore-end` covers the rest of the page. Should that be reported?
