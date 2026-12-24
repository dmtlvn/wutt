# 0005. Look for unmarked terms only where the wording is distinctive

**Status:** accepted, 2026-11-01

## Context

An agent that forgets to explain a term also forgets to mark it. So wutt has to find terms in plain text, or it misses exactly the pages it exists for. But "bank", "row" or "channel" are also everyday words, and reporting each one would bury the real problems.

## Decision

A form counts in plain text when it is distinctive:

- it has two or more words;
- or it is an acronym;
- or it is a rare English word, below 3.0 on the Zipf scale of the `wordfreq` library, which is about once per million words;
- or it is a form for inline code only.

Any other form counts only where a link marks it. `detect: always` or `never` overrides this for a single form. Rejected forms are always looked for.

Forms are listed in full. Matching by word stem was rejected, because stems join unrelated words such as "general" and "generate".

## Consequences

- There are few false alarms without any configuration.
- A term that is a common word can be used unexplained, and `wutt check` says nothing. `wutt term list --undetected` lists these terms, with the number of uses that wutt passes over. It isn't a rule, because leaving such a term alone is usually right.
- wutt has to carry a list of English words with their frequencies. [Record 0018](0018-word-list.md) explains which one.

## Open questions

- The options of a term's own name can't be changed. Repeating the name in `forms` with `plural: false` adds a form, and the name still matches its plural.
