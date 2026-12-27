---
wutt:
  requires: [writing.md]
---
# Managing the glossary

The glossary is the product: the project's agreed vocabulary, which the docs are checked against. This page is for the people who maintain it.

## Term entries

A term entry has five fields, and only the first two are required:

```yaml
# docs/glossary/mem_channel.yaml
name: memory channel
summary: One of the parallel lanes between the memory controller and the DRAM chips.
forms:
  - channel
  - regex: 'LPDDR4X? channels?'
    examples: [LPDDR4 channel, LPDDR4X channels]
    counterexamples: [LPDDR4 channelling]
reject:
  - memory lane
deprecated: false
```

| Field | Meaning |
|---|---|
| `name` | The display name. It is always a form, and fixes write it. |
| `summary` | One or two sentences, for tooltips, the generated glossary page and `wutt scope`. It is plain text, apart from backticks around code. It shouldn't use the term itself (G107). |
| `forms` | Synonyms, written as described below |
| `reject` | Wordings that must not be used for the term, written the same way |
| `deprecated` | `true` to retire the term, or the ID of the term that replaces it |

The file name is the [term ID](term:term_id), so two entries can't share one. An entry that wutt can't read, or that doesn't fit this schema, is an error (G101), and `wutt config schema --glossary` prints the schema for editors.

## Forms

A form is either a plain string, which is matched literally, or a mapping with these keys:

| Key | Default | Meaning |
|---|---|---|
| `text` or `regex` | | A literal wording, or a Python regular expression |
| `detect` | `auto` | Whether the form counts in plain text: `auto`, `always` or `never` |
| `case` | `ignore`, or `exact` for acronyms | Whether case matters |
| `plural` | `true` for literals | Also match the plural of the last word |
| `code` | `false` | Whether to look in inline code: `false`, `true` (prose and code) or `only` |
| `examples`, `counterexamples` | | For regular expressions: wordings the pattern must match, and must not |

With `detect: auto`, a literal counts in plain text if it has several words, is an acronym, or is a rare English word. A `code: only` literal always counts, because inline code is deliberate. Regular expressions count too, because nobody writes one by accident.

So a term whose name is a common word is checked only where a link marks it, and nobody notices when a page uses it unexplained. To see which terms that concerns, run:

```sh
wutt term list --undetected
```

For each one, wutt says why, and how often the docs use the word without a link. If most of those uses mean the term, turn detection on: repeat the name under `forms`, such as `- {text: row, detect: always}`. If the word often means something else, leave it as it is, because each of those uses would be reported too.

Agents will write regular expressions anyway, so wutt makes them safe instead of forbidding them:

- a pattern is wrapped in word boundaries, so `queues?` doesn't match inside "subqueues";
- a pattern that doesn't compile, or that matches the empty string, is an error (G104);
- matching has a time limit per paragraph, 50 milliseconds by default, and a pattern that hits it is reported and skipped (G104). Once slow patterns have taken 5 seconds in all, wutt skips them in the rest of the docs;
- a pattern that could use up the computer's memory is an error too (G104): one whose repeat counts, the numbers in braces, multiply as in `(?:a{99}){99}`, or one that calls itself, as with `(?R)`;
- `examples` and `counterexamples` are tests that run every time, and a failing one is an error (G105).

Two terms that share a form are reported (G103), and so is a regular expression of one term that matches another term's form.

## Rejected forms

A [rejected form](term:rejected_form) is a wording that names the term wrongly or misleadingly, often a name that an agent invented. Every occurrence in prose, including in headings and link text, is reported (V101), and its [unsafe fix](term:unsafe_fix) replaces it with the term's name. A regular expression catches spelling variants:

```yaml
name: DMA queue
summary: The instruction queue that holds data-movement instructions such as load, store and move.
reject:
  - regex: 'I/?O[- ]queues?'
    examples: [IO queue, I/O queues, IO-queue]
    counterexamples: [IOMMU queue]
```

A rejected form that matches a form of any term would make the rules impossible to satisfy, so it is an error (G106).

## Deprecated terms

A [deprecated term](def:deprecated_term) is one the project has retired, usually because a better name or a better concept replaced it. Its entry stays, so old links still resolve, but every mention of it is reported (V102):

```yaml
name: dataflow unit
summary: The old name for the compute queue.
deprecated: compute_queue
```

The unsafe fix replaces plain wording with the replacement's name, and rewrites a link's text and ID. A replacement that doesn't exist, or that is deprecated itself, is an error (G102).

Rejecting and deprecating solve different problems. Reject a wording that was never right. Deprecate a term that was a real term, with its own entry and links that need to move.

## Renames

Links name terms by ID, so changing a term's `name` changes no links. The old wording stays in the docs, and wutt finds it: link text that is no longer a form is reported (R103), and once the old name is added to `reject`, so is every plain occurrence.

Changing an ID is a refactoring:

```sh
wutt term rename mem_ch mem_channel
```

It rewrites every `def:`, `term:` and `fwd:` link, renames the file, and updates entries that name the old ID in `deprecated`. Two more commands help with entries: `wutt term new` writes a validated entry, and `wutt term deprecate ID --by NEW` retires one. Neither `new` nor `rename` ever overwrites another entry, not even one that wutt can't read because of a mistake in it.

## Who may change the glossary

That is a policy for the project, not something wutt enforces. In GitHub, a `CODEOWNERS` file can require a maintainer's review for every change to the glossary:

```text
/docs/glossary/  @docs-maintainers
```

An agent can still add terms as it writes, and review is where a bad name is caught. A wording that nobody registered is invisible to wutt's rules, so an agent's [hooks](term:hook) ask it to look for such names in its own text before it finishes. [Working with agents](working-with-agents.md#looking-for-new-terms) describes how.
