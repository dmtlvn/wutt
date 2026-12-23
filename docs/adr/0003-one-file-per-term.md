# 0003. Keep the glossary as one YAML file per term

**Status:** accepted, 2026-11-01

## Context

The glossary is the product: wutt is only as useful as the list of terms behind it. People and several agents edit it at the same time, often on parallel branches. A single `glossary.yaml` would conflict on nearly every merge.

## Decision

- Each term is one file. The file name is the term's ID, so two terms can't share one.
- An entry has five fields: `name`, `summary`, `forms`, `reject` and `deprecated`. Only the first two are required.
- wutt doesn't govern who may add terms. `CODEOWNERS` on the glossary folder already does that.

These fields were considered and dropped: the origin of a term, the reason a form is rejected, "see also" links, a maturity status, and declared prerequisites. The last one repeats what the definition's own text says, and wutt can infer it.

## Consequences

- Changing a term's name touches one file and no links (see [0004](0004-term-links.md)). Changing its ID is a refactoring, and `wutt term rename` does it.
- The reason for rejecting a name can only go in a YAML comment.
- A new project starts with an empty glossary and gets little from wutt until someone registers the main terms.
