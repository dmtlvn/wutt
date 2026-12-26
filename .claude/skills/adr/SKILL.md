---
name: adr
description: >-
  How to write, change, replace and review the Architecture Decision Records in `docs/adr/`: whether a choice
  needs an ADR at all, the form of the file, what makes each section good, the known anti-patterns, and the index
  line. Use when the user takes a design decision, before an ADR is written or edited, when a change goes against
  an existing ADR, and when asked to review an ADR or whether something needs one.
---

# Architecture Decision Records

An ADR tells a reader who was not there why a choice was made, and when to question it. The code shows what was chosen. It does not show the constraints, the options that lost, or the costs that were accepted: write those.

**The test of an ADR:** can a new reader, two years from now, decide from this file alone whether the reasons still hold?

## 1. Does it need an ADR?

Write an ADR if the choice is expensive to reverse (*"one-way doors"*), or if a new reader would reverse it by mistake. In wutt, a choice is expensive to reverse above all when other people's docs depend on it: `wutt.yaml`, a term entry, the markup, the codes of the rules, the output for programs. Otherwise the text goes elsewhere:

| What you have | Where it goes |
| --- | --- |
| a choice that is expensive to reverse | an ADR |
| what wutt does now, for a user | the page in `docs/` |
| how a part of the code works now | the docstring of its module |
| a question without an answer, a known bug | a GitHub issue |
| a plan, a trial, the log of the steps | the issue or the pull request |
| a small local choice (a constant, a tie-break) | a comment in the code that says why |
| a rule for working on wutt | `CONTRIBUTING.md`, or `CLAUDE.md` if it is only for agents, with an ADR only if the reason needs a record |

## 2. Before you write

1. **Read the ADRs of the area,** from the index `docs/adr/README.md`. If the new choice goes against one, stop and ask the user first.
2. **Make sure that there is a decision, and whose it is.** An ADR records what the user decided or delegated. Never write your own recommendation as an accepted decision. If the user has not chosen, give the options and ask.
3. **Collect the evidence:** the measurement and how it was made, the versions that were tried, the issue, the pull request. Do not write a reason or a rejected option that you cannot trace to a source. Ask, or say that it is not known.
4. **Keep private things out.** This repository is public. Do not name a private project or link to a private file. If the evidence is private, say what was measured and that the data is private.
5. **Take the next number.** Other branches can hold ADRs that `main` does not have yet: use the command below. Never use a number again, because comments in the code cite ADRs by number.

The highest numbers on all branches, from the root of the checkout:

```bash
git fetch -q origin
git for-each-ref --format='%(refname)' refs/heads refs/remotes/origin |
  while read -r b; do git ls-tree --name-only "$b" docs/adr/; done | sort -u | grep -E '/[0-9]{4}-' | tail -3
```

## 3. Template

The file is `docs/adr/NNNN-<short-name>.md`. Load the skill `wutt` before you write it, as for every page in `docs/`.

```markdown
# NNNN. <the decision as a *falsifiable* statement>

**Status:** proposed | accepted | deprecated | superseded by [NNNN](NNNN-<short-name>.md), YYYY-MM-DD

## Context

<The problem, constraints, and forces at play. State facts neutrally — no pitching the solution here.>

## Decision

<What we do and why - active and definite, no "could" or "should">
<One decision a file - if two parts could be reversed separately, they are two ADRs.>

## Alternatives

<The options that were rejected. At least one; must not be empty>

- **Option A/B/C:** <brief summary and the reason for the rejection>
- ...

## Consequences

- **Good:** <What becomes easier or guaranteed>
- **Bad:** <What becomes harder, slower, or more expensive; mandatory>
- **Risks and follow-ups:** <Technical debt incurred or mitigation required>
- **Revisit if:** <conditions that would prompt a review>

## Notes (optional)

- **YYYY-MM-DD:** <your note here>
- ...

## Related (optional)

<list of references: [NNNN](NNNN-<short-name>.md), [<page of the docs>](../<page>.md)>
```

Write plain, complete sentences, and avoid idioms and jargon. Explain a term where the reader first needs it. Aim for one or two pages. Link to the docs for the rest. Name a file of the code in backticks, without a link: the site is built with `--strict` and only knows the pages in `docs/`.

## 4. Anti-patterns

Common mistakes and pitfalls:

- **Vague title:** "Use X" or "Do Y" does not say what is chosen.
- **Generic reasoning:** "scalable, clean, standard": it would fit any project.
- **Post-hoc rationalization:** promotes a solution chosen in advance with pitchy context, weak reasons, no alternatives and no cost.
- **No real costs:** trivializes the choice.
- **No alternatives:** the list of rejected options is empty.
- **Dummy alternatives:** options that nobody would choose.
- **Invented reasoning:** rationalizes subjective, operational or historical reasons (which are a natural part of the decision process).
- **Hidden reason:** technical arguments for a choice made for time, cost or a limit.
- **Design document:** schemas, algorithms, tables of every case. They belong in the docs or in the docstring of the module.
- **Build log:** "Step 3 as built", a section for each issue or each test session.
- **Several decisions:** the title needs "and"; the parts have different reasons. These go in separate ADRs.
- **Silent rewrite:** the reasons of an accepted ADR changed without a trace.

## 5. Changing an accepted ADR

The old reasons are evidence: a reader must be able to see what was believed at the time.

Change an ADR in place if it is:

- a typing error, a broken link, a moved path
- a change of status
- a new fact, *but the decision stays*: add a dated note

Write a new ADR if:

- part of the decision or all of it is different; the old file stays with a "superseded by" status

Split an ADR that holds several decisions: the main decision keeps the number, because comments in the code cite it, and each other decision gets a new one. A dated note in both files says what moved.

Merge ADRs that describe the same decision for different cases: one new ADR replaces them all, and the old files stay with a "superseded by" status.

Remove an ADR only if its text never was a decision about wutt. Move the text to its place, and add the number to "Numbers no longer used" in the index.

## 6. Finish

1. Add or update the line in the table of `docs/adr/README.md`, with the title and the status of the file. A test compares them.
2. Update what the decision changes, in the same branch: the page in `docs/`, `CHANGELOG.md` if a user notices it, and the GitHub issue that it answers.
3. If the new ADR replaces an old one, find the places that cite the old number, and correct them: `git grep -nw NNNN`.
4. Run `.venv/bin/python tools/check.py`: it checks the page with wutt and builds the site.
5. The way to `main` is a pull request, as `CLAUDE.md` describes under "OPS".

## Reviewing an ADR

Answer these with a quote or a line from the file. Report a gap; do not fill it with a guess.

1. Does it follow the template?
2. Does each section follow the guidelines? Is it faithful in spirit?
3. Does it contain anti-patterns?
4. Is the language clear and neutral? Does it avoid idioms and jargon?
5. Do the paths and symbols exist, and does the status match both the code and the index?
