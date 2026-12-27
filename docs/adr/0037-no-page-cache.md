# 0037. wutt reads and parses every page on every run

**Status:** accepted, 2026-12-23

## Context

Some rules need all the pages, so wutt always looks at the whole docs folder, also after an edit of one page. wutt used to keep the parsed pages in a cache. That saved about a quarter of the time on 38 pages. But each new page made wutt load every page in the cache to find old ones, so the first run on large docs was very slow: 13.8 seconds instead of 2.0 on 300 generated pages. The format of the cache could also run code ([0036](0036-no-code-from-the-docs.md)).

## Decision

wutt keeps no parsed pages. What it does keep in `.wutt/cache` is what the [hooks](0012-agents.md) have told each session of an agent, and the plurals and word frequencies that it has looked up. The library for plurals, `inflect`, takes about a second to load, and a hook doesn't have to read the list of words each time.

## Alternatives

- **Repair the cache,** with JSON as its format and a cheaper way to remove old pages. It would still save only about a quarter of the time.

## Consequences

- **Good:** No result comes from a page that an earlier run parsed. A new version of the parser can't meet pages that an old one parsed.
- **Bad:** Each run on 38 pages takes about a third longer than with the cache.
- **Risks and follow-ups:** The time grows with the number of pages, and the hooks pay it after every edit in the docs.
- **Revisit if:** parsing becomes too slow for large docs. A cache can then return, but never in a format that can run code.

## Notes

- **2026-12-26:** Split off from [record 0015](0015-local-and-fast.md), which held this decision since 2026-12-23.
- **2026-12-27:** The plurals and word frequencies moved from `.wutt/cache` to a file in the user's home. A repository can bring a `.wutt/cache` of its own, and with a wrong frequency for a term in it, wutt took the term for an ordinary word and no longer reported it. The answers depend only on the words, so all projects can share them, and a new worktree starts with them. If wutt can't write to the home, as in the sandbox of an agent, it looks up each new word again on every run. The notes of the hooks stay in `.wutt/cache`, because they decide only what an agent hears again, and never what `wutt check` reports.
