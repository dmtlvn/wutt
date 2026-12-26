# 0003. Each term is one YAML file, named after its ID

**Status:** accepted, 2026-11-01

## Context

wutt checks the docs against a glossary, a list of terms. People and several agents edit it at the same time, often on parallel branches in Git.

## Decision

Each term is one YAML file in the glossary folder. The name of the file is the term's ID, which links in the docs use ([0004](0004-term-links.md)).

## Alternatives

- **One `glossary.yaml` for all terms.** It would conflict on nearly every merge. An early draft allowed it for small projects, but one way to store a glossary is enough.
- **A full database.** Makes glossary less readable and accessible from IDE or Github.

## Consequences

- **Good:** Parallel branches rarely change the same file. A change of a term's name touches one file and no links.
- **Bad:** A new project starts with an empty glossary, and gets little from wutt until someone registers the main terms. A change of a term's ID touches its file and every link to it. `wutt term rename` does that. A glossary can't be read from top to bottom in one file. `wutt term list` and the generated glossary page show all terms.
- **Risks and follow-ups:** Two files can still claim one ID, as `x.yaml` and `x.yml` do. wutt reads the first and reports the second as an error.
- **Revisit if:** glossaries grow so large that reading one file for each term slows down a check.

## Notes

- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md). The decision is the same. Corrected: the old text said that two terms can't share an ID. The fields of an entry moved to [0031](0031-fields-of-an-entry.md), and who may add terms to [0002](0002-remind-dont-gate.md). The earlier text is in commit `a4b946f`.
