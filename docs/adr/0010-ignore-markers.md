# 0010. Ignore markers need no reason, and wutt lists them all

**Status:** accepted, 2026-11-01

## Context

wutt sometimes takes a word for a term that isn't meant, and a rule is sometimes wrong about one sentence. If it is hard to silence, people and agents rephrase good text or switch the rule off. If nobody sees what was silenced, real problems stay hidden.

## Decision

- **An HTML comment exempts text from rules:** the next block, a range of blocks, or only one phrase, from all rules or from the ones it names. Front matter can exempt a whole page.
- **No reason is required.** Anything after `--` is a free comment.
- **`wutt ignores` lists every marker** with the text it covers, for a review.
- **A marker that silences nothing is reported** (I101), and so is one that names a rule that doesn't exist (I103).

## Alternatives

- **Require a reason for each marker, and set a budget.** An early draft did. It leads to reasons that say nothing, not to better decisions.
- **A baseline file,** which lists the problems that existed before, so that only new ones fail. With wutt's defaults, there is little to list ([0002](0002-remind-dont-gate.md)).

## Consequences

- **Good:** A false alarm costs a few seconds, so good text stays as it is.
- **Bad:** An agent can silence a rule just as fast. Only a review can tell whether it was right to.
- **Risks and follow-ups:** wutt doesn't judge a marker whose rules are all off. Otherwise, switching a rule off would make `--fix` delete its markers. An `ignore-start` without an end covers the rest of the page, and wutt doesn't say so ([issue 47](https://github.com/dmtlvn/wutt/issues/47)).
- **Revisit if:** reviews find that many markers hide real problems.

## Notes

- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md). The decision is the same. One open question became [issue 47](https://github.com/dmtlvn/wutt/issues/47). The earlier text is in commit `a4b946f`.
