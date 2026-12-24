# 0015. Stay local, deterministic and fast enough for a hook

**Status:** accepted, 2026-11-01; the page cache was removed on 2026-12-23

## Context

wutt runs after every edit an agent makes in the docs, and in CI. A check that sometimes gives a different answer teaches people to ignore it, and a slow one gets removed.

## Decision

- wutt makes no network calls and uses no language model. The same docs always give the same result.
- Slow libraries are imported only when needed. `inflect` takes about a second to load, so its answers are cached as JSON in `.wutt/cache/`, together with the word frequencies.
- The cache holds only JSON. wutt used to cache parsed pages with `pickle`, which runs code when it loads a file. A repository could carry such a file, and an ordinary `wutt check` would have run it.
- Pages are parsed on every run. The page cache saved about a quarter of the time on 38 pages, and its cleanup made the first run on large docs very slow.

## Consequences

- A deterministic tool can't judge whether an explanation is good.
- If parsing becomes too slow for large docs, a page cache may return, but never with `pickle`.
- `plugins` are code from the project, and they do run. That is their purpose, and they are named in `wutt.yaml`, where a reviewer can see them.
