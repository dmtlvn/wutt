---
wutt:
  requires: [getting-started.md]
---
# Writing with terms

This page explains how wutt finds terms in a page, how to mark them, and which wordings it notices without any markup.

## Mentions and forms

A [mention](def:mention) is one occurrence of a term on a page. wutt finds mentions in two ways: from links that name a [term ID](term:term_id), and from known wordings in plain text.

A [form](def:form) is a wording that counts as the term. The term's name is always a form, and the [term entry](term:term_entry) can list more, as synonyms or as regular expressions. For example:

- each form also matches the plural of its last word, so "DMA queue" matches "DMA queues", and "index" matches both "indexes" and "indices";
- a possessive such as "queue's" matches too;
- matching ignores case, except for acronyms, so "DMA" doesn't match "dma";
- a wording inside a hyphenated compound, such as "non-tiler", doesn't count;
- when two forms overlap, the longer one wins, so "bank row" is one mention, not a mention of "bank" followed by the word "row".

[Managing the glossary](managing-the-glossary.md) covers forms in full, including regular expressions.

## Plain mentions

A [plain mention](def:plain_mention) is a form that wutt finds in running text, without any link. Plain mentions are what make wutt useful for docs written by agents. An agent that forgets to mark a term still leaves a plain mention, and wutt can report it.

Not every form is safe to look for in plain text. "Bank" in a hardware project might mean a memory bank, a register bank or a bank of tests. Reporting every one of them would bury the real problems in false alarms. So a form is only looked for in plain text when it is distinctive:

- it has two or more words, like "DMA queue";
- it is an acronym, like "DMA";
- or it is a rare word in English, like "tiler": its frequency in the word list that comes with wutt is below 3.0 on the Zipf scale, which is about once per million words.

Common words such as "bank", "row" and "kind" count only where a link marks them. A maintainer can change this for any single form, for example to make "bank" count everywhere in a project where it only ever means a memory bank.

Plain text is searched in paragraphs, list items, table cells and link text. Code blocks, link destinations, HTML comments and front matter are skipped, and so is inline code, unless a form asks for it. That is useful for API terms: a form with `code: only` matches `` `kind` `` in inline code but never the English word "kind".

Besides standard Markdown with tables, wutt reads the text in:

- MkDocs admonitions (`!!! note` and `??? note`) and content tabs (`=== "Tab"`), where the title counts as a heading;
- HTML blocks, such as `<details>` or `<table>`, where you mark terms as in an [HTML page](#marking-terms);
- HTML elements with a `markdown` attribute, such as `<div markdown>`, where you write Markdown;
- GitHub alerts (`> [!NOTE]`) and `:::note` blocks.

It doesn't know other extensions. If one gives a meaning to an indented block, wutt takes that block for code, skips it, and doesn't warn about it. The same goes for text that a macro or an included file adds.

## Marking terms

Three link destinations mark a term explicitly. All three are ordinary Markdown links, and in HTML pages they work in `href` attributes:

| Markup | Meaning |
|---|---|
| `[channel](def:mem_channel)` | The definition site: the one place where the term is explained |
| `[channels](term:mem_channel)` | A term link: a use of the term that points the reader to its definition |
| `[channels](fwd:mem_channel)` | A [forward mention](fwd:forward_mention): the term is explained further down |

The link text is what the reader sees, and the destination carries the term ID, so the two can change independently. The link text should still contain one of the term's forms, so that the reader learns the name they will meet elsewhere. Rule R103 reports link text that doesn't.

A [highlight](def:highlight) is any marked mention: a `def:`, `term:` or `fwd:` link, or a [page link](fwd:page_link) that names the term. Highlighting is how a reader finds help with a term. How much to highlight is a matter of house style, and the H rules let a project check its choice: for example, that each section highlights a term's first mention, or that no term is highlighted twice on a page.

## Forward mentions

Natural writing often mentions a term just before explaining it:

```markdown
The phone's LPDDR4 memory has 4 [channels](fwd:mem_channel), 32 banks and 32-byte rows.
A [channel](def:mem_channel) is one of the parallel lanes between the memory controller and the DRAM chips.
```

The first mention isn't the definition, but the [forward mention](def:forward_mention) still records that "channels" is an important term, and promises the reader that its explanation follows. By default, the explanation has to follow on the same page. A forward mention that is never resolved is reported (O102), and so is one resolved only on a later page (O108). A project whose [reading order](term:spine) is designed for longer promises can allow those.

A forward mention also covers plain mentions of the same term in its own paragraph. Later paragraphs need the definition first, or rule O109 reports them.

## Page links

An ordinary link between two pages of the docs is a [page link](def:page_link). From wutt's point of view, a page link brings the target page within the reader's reach. A page link introduces a term when both of these hold:

- its text contains a form of the term, such as `[4 memory channels](hw/lpddr4.md)`;
- and the term is defined on the target page, or on a page reachable from it through more links.

So this works without any term link:

```markdown
The tiler spreads tiles over the 4 [memory channels](../hw/lpddr4.md) to avoid conflicts.
Tiles larger than one memory channel are split again.
```

A link whose text doesn't name the term introduces nothing. A reader following `[the memory layout](../hw/lpddr4.md)` isn't told that the page explains memory channels. When a later mention relies on such a link, the diagnostic says so. If the definition is beyond the target page, a reader has to keep clicking, and rule O104 reports that.

## Definitions

A definition site marks where a term is explained, and wutt checks a little of what surrounds it:

- **One definition per term.** A second `def:` link to the same term is an error (R102). Change it to a term link.
- **Not too short.** The [definition block](def:definition_block), the paragraph that holds the definition site, should have at least 12 words besides the term (D101). That catches stubs such as `The [tiler](def:tiler) tiles.`, not definitions that are long but unclear.
- **No circles.** Definitions that rely on each other in a cycle are reported (D104). Terms that really depend on each other belong in one paragraph, because all definitions in one paragraph count as made together.

A definition can rely on other terms, as long as the reader knows them at that point. [Reading order](reading-order.md) explains how wutt decides what the reader knows.
