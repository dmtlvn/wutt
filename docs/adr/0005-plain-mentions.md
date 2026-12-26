# 0005. Unmarked terms count only where their wording is distinctive

**Status:** accepted, 2026-11-01

## Context

An agent that forgets to explain a term also forgets to mark it. If wutt looked only at marked terms, it would miss the pages that need it most. But "bank", "row" and "channel" are also everyday words, and most of their uses don't mean the term.

## Decision

A form, which is a wording that counts as the term, counts in plain text if it is distinctive:

- it has two or more words;
- or it is an acronym;
- or it is a rare English word, below 3.0 on the Zipf scale, which is about once per million words;
- or it is a form for inline code only;
- or it is a regular expression, because nobody writes one by accident.

Any other form counts only where a link marks it. A form can say otherwise with `detect: always` or `never`. A wording that must not be used for a term is looked for in any case, unless it says `detect: never`.

Forms are listed in full.

## Alternatives

- **Look only at marked terms.** See "Context".
- **Look for every form.** The reports about everyday words would hide the real problems.
- **Look for word stems instead of full forms.** Stems join unrelated words, such as "general" and "generate".

## Consequences

- **Good:** There are few false alarms without any configuration.
- **Bad:** A term that is a common word can be used unexplained, and `wutt check` says nothing. `wutt term list --undetected` lists these terms, with the number of uses that wutt passes over. It isn't a rule, because leaving such a term alone is usually right.
- **Risks and follow-ups:** wutt needs a list of English words with their frequencies ([0018](0018-word-list.md)), so this works only in English ([0042](0042-english-only.md)). The options of a term's own name can't be set ([issue 49](https://github.com/dmtlvn/wutt/issues/49)).
- **Revisit if:** the terms that `--undetected` lists often turn out to be the ones that readers don't understand.

## Notes

- **2026-12-24:** `wutt term list --undetected` was added.
- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md). The decision is the same. Corrected: the old text left out regular expressions, and said that rejected wordings are always looked for. One open question became [issue 49](https://github.com/dmtlvn/wutt/issues/49). The earlier text is in commit `a4b946f`.
