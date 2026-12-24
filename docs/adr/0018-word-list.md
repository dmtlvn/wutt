# 0018. Carry the word list, not the library

**Status:** accepted, 2026-12-23

## Context

By [record 0005](0005-plain-mentions.md), a single word counts in plain text only if it is rare in English. That is one lookup in a word list, and it came from the `wordfreq` library. The library ships lists for about 40 languages. With its own dependencies it took up more than two thirds of a 91 MB install, and importing it took 0.4 seconds. Its author has declared the data final.

## Decision

- **wutt carries the English list itself,** as `wutt/data/english.txt.gz` (1.3 MB). It is the full list, so any `matching.common-word-zipf` works as before.
- **A small lookup replaces the library.** It splits words by the same Unicode rules, and combines the parts of a compound in the same way. In a comparison of 380,000 words, no ordinary word crossed the default threshold. Emoji, placeholder numbers such as "00", and some years do.
- **The file keeps its own licence,** CC BY-SA 4.0. `wutt/data/README.md` gives the licence and the sources, and the package metadata names both licences.

In the same change, three functions in `wutt/graph.py` replaced `networkx`, another 8 MB.

## Alternatives

- **Only the words above the threshold.** That would save about 1 MB, but a project that lowers the threshold would get wrong answers.
- **An optional dependency.** The same docs would then give different results on different machines.

## Consequences

- An install takes about 20 MB instead of 91.
- The package is no longer purely MIT. A company that scans licences will see CC BY-SA for the word list. The licence covers that file, not wutt's code, and not the docs that wutt checks.
- `tools/word_list.py` writes the file again from `wordfreq`, if that is ever needed.
