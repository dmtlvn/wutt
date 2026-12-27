---
wutt:
  requires: [writing.md]
---
# Managing the glossary

The glossary is the vocabulary that the project has agreed on, and wutt can only be as good as the glossary is. This page is for the people who maintain it.

## Term entries

A term entry has five fields. Only the first two are required:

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
| `name` | The name that the docs should use. It is always a form, and fixes write it. |
| `summary` | One or two sentences for tooltips, `wutt scope`, and the page on your site that lists all terms. It is plain text, apart from backticks around code. It shouldn't use the term itself (G107). |
| `forms` | Other wordings that the docs may use, as [described below](#forms) |
| `reject` | Wordings that the docs must not use for the term, written in the same way |
| `deprecated` | `true` to retire the term, or the ID of the term that replaces it |

The file name is the [term ID](term:term_id), so two entries can't have the same one. If wutt can't read an entry, or the entry doesn't fit this format, that is an error (G101). `wutt config schema --glossary` prints the format as a JSON Schema for your editor.

`wutt term new` writes a new entry and checks it. It never replaces an entry, not even one that wutt can't read.

## Forms

A form is either a plain string, which wutt looks for as it is, or a mapping with these keys:

| Key | Default | Meaning |
|---|---|---|
| `text` or `regex` | | A wording, or a Python regular expression. Each form has one of the two. |
| `detect` | `auto` | Whether wutt looks for the form in plain text: `auto`, `always` or `never` |
| `case` | `ignore`, or `exact` for a `text` that is an acronym | Whether upper and lower case matter |
| `plural` | `true` | Whether the plural of the last word counts too. Only for `text`. |
| `code` | `false` | Where to look: only in prose (`false`), in prose and inline code (`true`), or only in inline code (`only`) |
| `examples`, `counterexamples` | | Wordings that the pattern must match, and must not match. Only for `regex`. |
| `raw` | `false` | Use the pattern as it is, without word boundaries around it. Only for `regex`. |

With `detect: auto`, wutt looks for a `text` form in plain text if it has several words, is an acronym, or is a rare English word. It also looks for every form with `code: only` and every regular expression, because nobody writes those by accident.

### Terms that are everyday words

If the name of a term is a common word, wutt checks the term only where a link marks it. So wutt doesn't report a page that uses the term without an explanation. This command lists the terms with this problem:

```sh
wutt term list --undetected
```

For each term, it gives the reason, and how often the docs use the word without a link. If most of those uses mean the term, tell wutt to look for the word everywhere. To do that, repeat the name under `forms`:

```yaml
name: row
summary: The part of a memory bank that one access opens.
forms:
  - {text: row, detect: always}
```

If the word often means something else, leave the entry as it is. Otherwise wutt reports those uses too.

### Regular expressions

A regular expression can match too much, or take very long. wutt limits the damage:

- **Word boundaries.** wutt matches only whole words, so `queues?` doesn't match inside "subqueues". `raw: true` turns that off.
- **Patterns that can't work.** A pattern that doesn't compile, or that matches the empty string, is an error (G104).
- **Slow patterns.** A pattern may take 50 milliseconds for each paragraph. wutt skips a slower one there and reports it (G104). If slow patterns have taken 5 seconds in all, wutt skips them in the rest of the docs.
- **Patterns that need too much memory.** Two kinds are an error (G104). In one, the repeat counts multiply, as in `(?:a{99}){99}`. The other calls itself, as with `(?R)`.
- **Tests.** wutt tries the `examples` and `counterexamples` on every run, and a wrong result is an error (G105).

wutt also reports two terms with the same form, and a regular expression that matches a form of another term (G103).

## Rejected forms

A [rejected form](term:rejected_form) is a wrong or misleading name for the term, often one that an agent invented. wutt reports it everywhere in prose, also in headings and link text (V101). The [unsafe fix](term:unsafe_fix) replaces it with the name of the term.

A regular expression finds several spellings:

```yaml
name: DMA queue
summary: The instruction queue that holds data-movement instructions such as load, store and move.
reject:
  - regex: 'I/?O[- ]queues?'
    examples: [IO queue, I/O queues, IO-queue]
    counterexamples: [IOMMU queue]
```

A rejected form must not match a form of any term (G106). Otherwise the docs could never satisfy both.

## Deprecated terms

A [deprecated term](def:deprecated_term) is one that the project has retired, usually because a better name or a better concept replaced it. The entry stays, so old links still work, but wutt reports every mention of the term (V102):

```yaml
name: dataflow unit
summary: The old name for the compute queue.
deprecated: compute_queue
```

The unsafe fix replaces the old name with the name of the new term. In a link, it replaces the text and the ID. A new term that doesn't exist, or that is also deprecated, is an error (G102).

`wutt term deprecate ID --by NEW` changes the entry for you.

Reject a wording that was never right. Deprecate a term that was right once, so that it has an entry, and links that have to move.

## Renames

**To change the name of a term,** edit `name` in its entry. Links use the ID, so they still work. The docs still have the old name, and wutt helps you to find it. It reports the text of a link that is no longer a form (R103). If you add the old name to `reject`, wutt reports every other use too.

**To change the ID of a term,** run this command:

```sh
wutt term rename mem_ch mem_channel
```

It changes every `def:`, `term:` and `fwd:` link, the name of the file, and every entry that has the old ID under `deprecated`. It never replaces another entry.

## Who may change the glossary

Each project decides that, and wutt doesn't enforce it. On GitHub, a `CODEOWNERS` file can require a review by a maintainer for each change to the glossary:

```text
/docs/glossary/  @docs-maintainers
```

An agent can still add terms while it writes, and the review is the place to find a bad name. No [rule](term:rule) can find a name that nobody registered. So the [hooks](term:hook) ask an agent to [look for such names](working-with-agents.md#looking-for-new-terms) in its own text.
