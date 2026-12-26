# 0042. wutt understands only English

**Status:** accepted, 2026-10-30

## Context

wutt looks for terms in plain text. To do that, it needs the plural of a term's name and of its other forms, and it has to know whether a word is common, because "bank" in a sentence often doesn't mean the term ([0005](0005-plain-mentions.md)). Both depend on the language of the docs.

## Decision

wutt supports docs in English. There is no setting for the language, and other languages aren't tested.

## Alternatives

- **Support several languages.** `wordfreq`, the source of the word list, has data for about 40. But `inflect`, the library for plurals, knows only English, and other languages change words in more ways than a plural.

## Consequences

- **Good:** wutt carries one word list instead of about 40 ([0018](0018-word-list.md)).
- **Bad:** In other languages, wutt misses many forms of a word. In a German page, it finds "Kanal" but not the plural "Kanäle". Many common words of the language count as rare, because English texts hardly use them, so wutt also reports them where they don't mean the term.
- **Risks and follow-ups:** wutt doesn't notice that a page isn't in English, and reports its results as usual.
- **Revisit if:** people want to use wutt for docs in another language, and somebody who knows it can check the results.

## Notes

- **2026-12-26:** Written down, after the maintainer confirmed it. The first design draft of 2026-10-30 already said so.
