# 0034. Only three parts of wutt may change without instructions in the changelog

**Status:** accepted, 2026-12-24

## Context

A project's docs depend on wutt: on `wutt.yaml`, the term entries, the links, and the comments that silence a rule ([0010](0010-ignore-markers.md)). Before the repository became public, wutt had been used on one large set of docs. Some parts had hardly been used there, or not at all.

## Decision

- **Three parts are unstable:** `wutt render`, the setting `term-style: highlight`, and the Python interface for a project's own rules. Any release may change them.
- **The other parts may change before version 1.0, too, but the changelog then says what to do.**

## Alternatives

- **Start with version 1.0 and promise that nothing breaks.** The maintainer didn't consider wutt ready for that.

## Consequences

- **Good:** A project knows which parts it can use without staying on one version of wutt.
- **Bad:** Whoever uses an unstable part has to install a fixed version and read the changelog before an upgrade.
- **Risks and follow-ups:** Someone who doesn't read the changelog learns of a change only when a check fails. New rules have a decision of their own ([0043](0043-new-rules-start-in-preview.md)).
- **Revisit if:** version 1.0 is being prepared.

## Notes

- **2026-12-26:** Written down. The unstable parts were decided in [pull request 5](https://github.com/dmtlvn/wutt/pull/5) and were only in [Adopting wutt](../adopting.md#what-may-still-change).
