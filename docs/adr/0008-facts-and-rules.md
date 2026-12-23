# 0008. Collect facts permissively and let rules judge them

**Status:** accepted, 2026-11-01

## Context

"Does the reader know this term here?" has several answers. The page may have explained it, linked it, or announced it, or an earlier page may have. Which of these is good enough differs between projects. Early drafts had a setting for each question, and the settings started to interact.

## Decision

wutt works in two steps.

1. The engine builds one model of the docs. For every mention, it records **every** reason the reader might know the term: `defined`, `linked`, `inherited` or `announced`, with details such as the distance. It judges nothing and has no options.
2. Rules read the model and decide which reasons they accept. A rule about reasons fires only when a mention has none that it accepts.

Two choices within the model:

- A link to another page introduces only the terms its text names. If it introduced everything that page defines, readers would be assumed to know terms they never heard of.
- All definitions in one paragraph count as made together, so that terms can be explained through each other.

## Consequences

- A new question usually needs a new rule and no change to the engine.
- Rules never read files or parse Markdown, so they stay short and work for Markdown and HTML alike.
- The model is a contract as soon as someone writes a plugin against it. Until it has settled, plugins may break between versions.

## Open questions

- O104 reports the link whose target is too far from the definition, but not the later mentions that rely on it.
- R102 calls the second definition in path order the extra one, not the second in reading order.
