---
name: new-rule
description: >-
  How to add a rule to wutt, or change what an existing rule reports: where it goes, what it may use, its
  examples, scenarios and generated docs. Use before creating or editing a file in wutt/rules/.
---

# Adding or changing a rule

1. **Is it a rule?** Read `docs/adr/0009-every-question-is-a-rule.md`. If the question only moves a threshold of an existing rule, add an option there. If the facts it needs don't exist, add them to `wutt/facts.py` as facts, without judging them (`docs/adr/0008-facts-and-rules.md`).
2. **Look at a neighbour.** Open a rule of the same category in `wutt/rules/`, and take the next free code. Never reuse a code.
3. **Write the docstring first:** one line that says what is wrong, a "Why" section written for someone who just got the message, and examples. At least one must fail and one must pass. Add the near miss that must stay silent.
4. **Write `check`.** Yield diagnostics through `self.at(...)` and the other helpers. Give every diagnostic ways out that a writer can act on. Give it a fix only if there is exactly one right answer (`docs/adr/0011-fixes.md`).
5. **Set the level and the version.** A new rule gets `status="preview"`, and `since` with the version of wutt that it will be released in. Only broken data is an `error` by default.
6. **Test it:** `.venv/bin/wutt rule CODE --test`. Then add scenarios in `tests/scenarios/<category>/` for headings, HTML pages, ignore markers, and how it works together with related rules. Decide what they should expect before you run wutt.
7. **Measure the noise.** Run it on `docs/` and on any real docs you have: `.venv/bin/wutt check --select CODE --statistics`. Report the numbers. A rule that is wrong more than one time in ten isn't ready.
8. **Regenerate and record:** `.venv/bin/wutt rule --all --format md > docs/reference/rules.md`, then `.venv/bin/python -m pytest --snapshot-update`. Read the diff. Add a line to `CHANGELOG.md`.
