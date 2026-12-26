# 0040. The wording of a rule's message is an interface: it says what to do, and tests pin it

**Status:** accepted, 2026-11-01

## Context

An agent acts on the exact words of a message. It often has no other information about the rule at that moment. So the wording is an interface, like the name of a command, although it looks like text that anyone can improve while working on something else.

## Decision

- **Each reported problem comes with the ways out:** what the writer can do, as far as possible without looking anything up. If several repairs are right, it lists all of them ([0011](0011-fixes.md)).
- **The complete output of every scenario, which is a small set of docs in `tests/scenarios/`, and of every failing example of a rule is kept as a snapshot,** a file that the tests compare with. A change of wording then shows up in review.

## Alternatives

- **A code, such as O101, and a short message, with the explanation in the reference.** The agent would need another step to find out what to do.
- **Tests that compare only the code and the place.** The scenarios do that for what they expect. A changed message would pass unnoticed.

## Consequences

- **Good:** An agent can act on a message without looking up the rule. Nobody changes the message of a rule by accident.
- **Bad:** Each change of wording also changes snapshots, sometimes many. The messages are long, so a hook shows at most 20 at a time.
- **Risks and follow-ups:** `pytest --snapshot-update` accepts any output, so its diff has to be read. The hooks' own sentences and the errors of commands have no snapshots. The format for GitHub leaves out the ways out, and so does O112 (invalid-page-settings) if it can't read a page's front matter at all.
- **Revisit if:** agents act on the [JSON output](0038-version-of-the-json.md) instead of the text.

## Notes

- **2026-12-26:** Written down. The snapshots were part of record 0016, which is no longer used, and the ways out were part of [0011](0011-fixes.md), both since 2026-11-01.
