# 0009. Every judgement about the docs is a rule that a project can set

**Status:** accepted, 2026-11-01

## Context

Projects disagree about what good docs are, and new questions keep coming up. Whatever wutt assumes, some project will want it otherwise.

## Decision

- **Each question is a rule** with a code, a name, a level (`off`, `warn` or `error`) and sometimes options.
- **The engine does the rest:** which rules run, at what level, ignore markers, fixes and output. A rule knows nothing about any of it.
- **A new question gets a new rule** if it judges a different fact, or if projects will want a different level for it. It gets an option if it only moves a threshold. It never gets a mode for the whole tool.
- **A project's own questions are rules, too.** It adds them as plugins, which are Python files or packages, and they have the same shape.

Presets are files of rule levels that a project starts from, so that it doesn't have to set each rule.

## Alternatives

- **Opinions built into the engine.** A project couldn't switch them off one at a time.
- **Fixed kinds of pages,** each with its own set of rules. The first draft had four. Levels for the files that match a pattern do the same and more.

## Consequences

- **Good:** A project can turn off any opinion of wutt without losing the others. A new question is one new file.
- **Bad:** The list of rules is long, 36 at the moment. Presets and categories keep it manageable.
- **Risks and follow-ups:** Two rules can contradict each other if a project sets them so ([issue 48](https://github.com/dmtlvn/wutt/issues/48)). Page settings may need a category of their own ([issue 46](https://github.com/dmtlvn/wutt/issues/46)).
- **Revisit if:** most projects end up with the same long list of changed levels.

## Notes

- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md). The decision is the same. That a rule's documentation and tests live in its module moved to [0033](0033-docs-of-a-rule.md), and preview and the codes of rules to [0043](0043-new-rules-start-in-preview.md). Why the preset `strict` leaves out O110 is in `wutt/presets/strict.yaml` and, with numbers, in [pull request 5](https://github.com/dmtlvn/wutt/pull/5). Two open questions became issues [45](https://github.com/dmtlvn/wutt/issues/45) and [46](https://github.com/dmtlvn/wutt/issues/46). The earlier text is in commit `a4b946f`.
