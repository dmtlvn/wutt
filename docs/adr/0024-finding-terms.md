# 0024. The agent, not wutt, looks for unregistered terms

**Status:** accepted, 2026-12-24

## Context

wutt checks the terms in the glossary. It doesn't see a name that nobody registered, and names that an agent makes up while writing are exactly the problem wutt is for. Rule V103 looked for such names by their form: repeated acronyms, repeated phrases that end in a word like "queue", and wordings such as "we call X". A trial on eight sets of docs without their glossaries ([issue 7](https://github.com/dmtlvn/wutt/issues/7)) showed how well it worked:

- **It was usually wrong.** Of 257 reports checked by hand, 37% were terms.
- **It missed most terms.** It found none of the 25 terms in wutt's own glossary, and between 11% and 33% of those in five others. Many terms are ordinary words with a special sense, and nothing in their form shows it.
- **A language model did much better.** Of the names that one listed, 77% were in the glossary, which it hadn't seen.

## Decision

- **V103 is removed.**
- **The [hook](term:hook) that runs when the agent stops asks it to look for new terms in its own text.** It does so once a session has written about a sentence or more and no errors remain, and keeps the agent from finishing that one time. The agent settles each name that a newcomer wouldn't know: it says it in plain words, uses the glossary's name, explains it on the spot, or registers it.
- **wutt asks and doesn't judge.** It asks only once about the same text, and only about text that is new since the last commit before the session changed the page.
- **The [skill](term:skill) gives the same instructions,** for agents without hooks and for docs that exist already.

## Alternatives

- **Improve V103.** With a better sense of where a phrase starts and ends, 64% of the phrases were terms, but it still missed most terms.
- **A tagger,** which marks each word as a noun, a verb and so on. It did no better.
- **Let wutt ask a language model.** wutt would then need a network or a model, and could give a different answer each time ([0015](0015-local-and-fast.md)).

## Consequences

- **Good:** Agents leave fewer names unexplained. An agent that loads the skill settles most of them while it writes. The question is there for agents that skip the skill or forget its advice. Two small tests with three sessions each show both: with the old skill, the question brought the names that readers didn't know from 21 down to 9. With the new one, 8 were left before it and 8 after it ([pull request 25](https://github.com/dmtlvn/wutt/pull/25)).
- **Bad:** The agent has to work a little longer, between 6 and 28 seconds in the tests. Nothing looks for unregistered terms in CI, or in pages that people write.
- **Risks and follow-ups:** wutt can't tell whether the agent looked carefully, and agents overlook names, too. `--no-review` turns the question off.
- **Revisit if:** something finds unregistered terms by itself and is right in nine of ten reports, which is what wutt asks of a rule.

## Notes

- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md). The decision is the same. The details of the trial and the tests are shorter here. The earlier text is in commit `a4b946f`.
