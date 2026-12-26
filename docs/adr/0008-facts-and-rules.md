# 0008. The engine records every reason why a reader may know a term, and rules judge them

**Status:** accepted, 2026-11-01

## Context

"Does the reader know this term here?" has several answers. The page may have explained it, linked to an explanation, or announced that one follows, or an earlier page may have explained it. Which of these is good enough differs between projects.

## Decision

wutt works in two steps.

1. **The engine builds one model of the docs, the facts.** For every mention of a term, it records every reason why the reader might know the term: `defined`, `linked`, `inherited` or `announced`, with details such as the distance. It judges nothing.
2. **Rules read the facts and decide which reasons they accept.** A rule about reasons reports a mention only if it accepts none of them.

Three settings change what the engine records: `section-level`, `term-style`, and the limits under `matching`. Every other question belongs to a rule ([0009](0009-every-question-is-a-rule.md)).

## Alternatives

- **A setting in the engine for each question.** Earlier drafts had one for how far an announcement reaches, and one for where it has to be resolved. The settings started to interact.

## Consequences

- **Good:** A new question usually needs a new rule and no change to the engine. Rules never read files or parse Markdown, so they stay short and work for Markdown and HTML alike.
- **Bad:** The engine computes reasons that a project may never ask about. The facts are a contract as soon as someone writes a rule outside wutt, so a change can break such rules ([0034](0034-what-may-change.md)).
- **Risks and follow-ups:** Each of the three settings changes the results of many rules at once.
- **Revisit if:** a new question can't be answered without a fourth setting.

## Notes

- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md). The decision is the same. Corrected: the old text said that the engine has no options. Which links introduce a term moved to [0032](0032-what-introduces-a-term.md). That all definitions in one paragraph count as made together is still so, and is in `wutt/facts.py`. Two open questions became issues [44](https://github.com/dmtlvn/wutt/issues/44) and [45](https://github.com/dmtlvn/wutt/issues/45). The earlier text is in commit `a4b946f`.
