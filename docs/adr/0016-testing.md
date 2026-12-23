# 0016. Test in layers, and pin the wording

**Status:** accepted, 2026-11-01

## Context

Most of wutt's code is written by agents, so the tests have to state what is intended, not repeat what the code does. wutt's messages are also its interface: an agent acts on their exact words.

## Decision

| Layer | What it holds |
|---|---|
| Examples in each rule's docstring | The smallest case that fails and the smallest that passes, for every rule |
| Scenarios, in `tests/scenarios/` | Small doc sets with the exact diagnostics expected. One behaviour each, named after it. |
| Properties, with Hypothesis | What holds for any docs: safe fixes don't change the visible text, positions point at the source, Markdown and HTML agree, arbitrary input never crashes wutt |
| Tests of commands, hooks and files | What a user or an agent sees, and which files change |

- The full output of every scenario and every failing example is also kept as a snapshot. A change of wording shows up in review.
- The expected result of a scenario comes from these records and the rule's documentation, not from running wutt. A known bug is written down with `xfail`.
- wutt checks its own docs, and they must pass without a warning.

## Consequences

- `pytest --snapshot-update` accepts any output, so its diff has to be read.
- High coverage says little here. A review in December 2026 found its bugs in commands, hooks and file handling, in lines the tests did run. Each of those bugs now has a test.
- `mutmut run` shows which changes to the code no test notices. It takes about half an hour, so it isn't part of the normal checks.
