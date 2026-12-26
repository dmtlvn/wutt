# 0018. wutt carries the English word list instead of the wordfreq library

**Status:** accepted, 2026-12-23

## Context

By [record 0005](0005-plain-mentions.md), a single word counts in plain text only if it is rare in English. That is one lookup in a word list, and it came from the `wordfreq` library. The library has lists for about 40 languages. With its own dependencies it took up more than two thirds of a 91 MB install, and importing it took 0.4 seconds. Its author has declared the data final.

## Decision

- **wutt carries the English list itself,** as `wutt/data/english.txt.gz` (1.3 MB). It is the full list, so any `matching.common-word-zipf` works as before.
- **A small lookup replaces the library.** It splits words by the same Unicode rules, and combines the parts of a compound in the same way.
- **The file keeps its own licence,** CC BY-SA 4.0. `wutt/data/README.md` gives the licence and the sources, and the package metadata names both licences.

## Alternatives

- **Keep the library.** It is most of the install, for one lookup.
- **Only the words above the threshold.** That would save about 1 MB, but a project that lowers the threshold would get wrong answers.
- **An optional dependency.** The same docs would then give different results on different computers.

## Consequences

- **Good:** An install takes about 20 MB instead of 91. Part of that comes from `networkx`, which was removed in the same change.
- **Bad:** The package is no longer purely MIT. A company that scans licences will see CC BY-SA for the word list. The licence covers that file, not wutt's code, and not the docs that wutt checks.
- **Risks and follow-ups:** The lookup isn't identical to the library. In a comparison of 380,000 words, no ordinary word crossed the default threshold, but emoji, placeholder numbers such as "00", and some years do. `tools/word_list.py` writes the file again from `wordfreq`, if that is ever needed.
- **Revisit if:** wutt gets a second language ([0042](0042-english-only.md)).

## Notes

- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md). The decision is the same. Why wutt has its own graph code instead of `networkx` moved to `wutt/graph.py`. The earlier text is in commit `a4b946f`.
