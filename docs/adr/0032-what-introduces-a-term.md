# 0032. A link to a page introduces only the terms that its text names and that it leads to

**Status:** accepted, 2026-11-01

## Context

A page should introduce a term before it uses it. A link can do that, because the reader can follow it to the explanation. There are two kinds: a `term:` link, which names a term by its ID ([0004](0004-term-links.md)), and an ordinary link to a page that defines the term. The rules need to know which of these count.

## Decision

- **A `term:` link introduces its term,** even if no page defines it yet. Another rule reports the missing definition (D103).
- **A link to a page introduces only the terms that its text names,** and only if their definition is on that page or can be reached from there by links. A rule judges how far away it may be (O104).
- **A mark without a link introduces nothing.** With the setting `term-style: highlight`, a `term:` link is shown as a mark that nobody can follow, so it doesn't count.

## Alternatives

- **A link introduces every term that its target defines.** Readers would then be assumed to know terms that they have never heard of.
- **A fixed limit for the distance to the definition.** An earlier draft had one in the engine. How far is too far is a judgement, so it became a rule ([0009](0009-every-question-is-a-rule.md)).

## Consequences

- **Good:** A page outside the [reading order](0007-reading-order.md) needs only one link for each term that it doesn't explain.
- **Bad:** wutt assumes that the reader follows the link or doesn't need to. If neither is true, the term stays unexplained, and wutt says nothing. The same docs get other results with `term-style: highlight`, although the setting looks like a matter of style.
- **Risks and follow-ups:** O104 reports the link, but not the later uses that rely on it ([issue 44](https://github.com/dmtlvn/wutt/issues/44)).
- **Revisit if:** `term-style: highlight`, which is unstable ([0034](0034-what-may-change.md)), is removed.

## Notes

- **2026-12-26:** Split off from [0004](0004-term-links.md), [0008](0008-facts-and-rules.md) and [0013](0013-rendering.md), which each held a part of this decision since 2026-11-01.
