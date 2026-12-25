# 0024. Ask the agent to find unregistered terms

**Status:** accepted, 2026-12-24

## Context

wutt checks the terms in the glossary. A name that nobody registered is invisible to it, and names that an agent makes up while writing are exactly the problem wutt is for. Rule V103, which ran only in projects that turned it on, looked for such names: repeated acronyms, repeated phrases that end in a word like "queue" or "unit", and wordings such as "we call X".

It was tried on eight sets of docs with their glossaries emptied: wutt's own, a private one, and the docs of IREE, uv, Kubernetes, Istio, Prometheus and the Rust book.

- **It was usually wrong.** Of 257 reports checked by hand, 37% were terms. Most of the others were pieces of sentences or names that every reader knows.
- **It missed most terms.** It found none of the 25 terms in wutt's own glossary, and between 11% and 33% of those in five others. Many terms are ordinary words with a special sense, such as "band" or "line", and nothing in their form gives them away.
- **Tuning didn't help enough.** With a better sense of where a phrase starts and ends, 64% of the phrases were terms. A tagger, which marks each word as a noun, a verb and so on, did no better, and allowing any ending or single rare words brought it down to about 34%.

A language model does much better. Given pages without their glossary, one listed names of which 77% were in the glossary of the private docs, which it can't have seen before.

## Decision

- **V103 is removed.** Its code isn't used again.
- **The stop hook asks the agent to look for new terms in its own text.** This is the [hook](term:hook) that runs when the agent wants to finish. Once a session has written about a sentence or more of new text, and no errors remain, the hook keeps the agent from stopping once. It asks for the names that a newcomer wouldn't know, and to settle each: say it in plain words, use the glossary's name, explain it on the spot, or register it.
- **wutt asks and doesn't judge.** It can't tell whether the agent looked carefully, and it doesn't hold it a second time for the same text.
- **Only new text counts.** wutt compares the words on a page with the last commit before the session changed it. A corrected typo, moved text, code, markup or a renamed page doesn't lead to a question.
- **The [skill](term:skill) gives the same instructions,** for agents without hooks and for reviewing docs that exist already. While it is active, the agent may run `wutt term new` without asking, because that only adds a file, and never replaces one.
- **`--no-review` turns the question off.**

## Tested

In each of two runs, three Claude Code sessions, with the language model Claude Sonnet, each wrote a page about code they hadn't seen, and then got the question. Other agents read the pages without knowing which version they had, and counted the names left unexplained:

| Run | Before the question | After it |
|---|---|---|
| A prototype of the question, with the old skill | 21 | 9 |
| The finished question, with the new instructions in the skill | 8 | 8 |

- **Both ways lead to about the same result.** Agents that load the skill now settle most names while they write, and the question then adds little. It is there for agents that skip the skill or forget its advice.
- **V103 would have reported 3 of the 21 names.**
- **The agents did criticise their own names.** One called a phrase its "own coinage" and replaced it.
- **The question cost between 6 and 28 seconds.** An agent that corrected a typo wasn't asked.

## Consequences

- `wutt check` still uses no language model and gives the same answer every time. The judgement is the agent's.
- Nothing looks for unregistered terms in CI, or in pages that people write. That is left to review.
- The agent overlooks names too. In the test, one never explained "MCP", the Model Context Protocol, which connects agents to tools.
- The tests were small, and the readers of the two versions weren't the same. If acronyms turn out to be what agents overlook, the question can name the ones that a page never spells out.
