---
wutt:
  requires: [getting-started.md]
---
# Writing with terms

This page explains how wutt finds the terms in a page, how to mark them, and which wordings it notices without a link.

## Mentions and forms

A [mention](def:mention) is one occurrence of a term on a page. wutt finds mentions in two ways: from links that name a [term ID](term:term_id), and from known wordings in plain text.

A [form](def:form) is a wording that counts as the term. The name of the term is always a form. The [term entry](term:term_entry) can list more forms, as synonyms or as regular expressions. wutt matches a form like this:

- **Plurals count.** "DMA queue" matches "DMA queues", and "index" matches both "indexes" and "indices".
- **Possessives count,** such as "queue's".
- **Upper and lower case are the same,** so "DMA queue" matches "dma queue". Only a form that is a single acronym, such as "DMA", has to match exactly.
- **A part of a compound with a hyphen doesn't count.** "tiler" doesn't match "non-tiler".
- **The longer form wins.** If "bank" and "bank row" are both forms, the text "bank row" is one mention of the second.

[Managing the glossary](managing-the-glossary.md) covers forms in full, with regular expressions.

## Plain mentions

A [plain mention](def:plain_mention) is a form that wutt finds in running text, without a link. An agent that forgets to mark a term still leaves a plain mention, so wutt can report it.

Not every form is safe to look for in plain text. In a hardware project, "bank" can mean a memory bank, a register bank or a bank of tests. If wutt reported each of them, nobody would see the real problems between the false alarms. So wutt looks for a form in plain text only if it is one of these:

- two or more words, such as "DMA queue";
- an acronym, which is a word of two or more capital letters, such as "DMA";
- a rare English word, such as "tiler".

wutt comes with a list of English words and how often they occur. A word is rare if it occurs less than about once in a million words. That is 3.0 on the Zipf scale, a logarithmic scale for the frequency of words.

Common words such as "bank", "row" and "kind" count only where a link marks them. A maintainer can [change this for each form](managing-the-glossary.md#forms), for example in a project where "bank" always means a memory bank.

### Where wutt looks

wutt looks for plain mentions in paragraphs, headings, list items, table cells and the text of links. It skips code blocks, link destinations, HTML comments and front matter. By default, [rule](term:rule) O101, which reports unexplained terms, leaves out headings.

It also skips inline code, unless a form asks for it. That helps with the names of an API. For example, a form with `code: only` matches `` `kind` `` in inline code, but never the English word "kind".

Besides standard Markdown with tables, wutt reads the text in:

- MkDocs admonitions (`!!! note` and `??? note`) and content tabs (`=== "Tab"`), where the title counts as a heading;
- HTML blocks, such as `<details>` or `<table>`, where you mark terms as in an [HTML page](reference/html.html);
- HTML elements with a `markdown` attribute, such as `<div markdown>`, where you write Markdown;
- GitHub alerts (`> [!NOTE]`) and `:::note` blocks.

wutt doesn't know other Markdown extensions. If one uses indented blocks, wutt takes them for code and skips them without a warning. It also doesn't see text that a macro or an included file adds.

## Marking terms

Three kinds of links mark a term. They are ordinary Markdown links, and in an HTML page they work in `href` attributes:

| Markup | Meaning |
|---|---|
| `[channel](def:mem_channel)` | The [definition site](term:definition_site): the one place that explains the term |
| `[channels](term:mem_channel)` | A [term link](term:term_link): a use of the term that points the reader to its definition |
| `[channels](fwd:mem_channel)` | A [forward mention](fwd:forward_mention): the explanation follows further down |

The reader sees the text of the link, and the destination has the term ID. So you can change one without the other. But the text should contain a form of the term, because the reader learns the name from it. Rule R103 reports a text that doesn't.

A [highlight](def:highlight) is any marked mention: a `def:`, `term:` or `fwd:` link, or a [page link](fwd:page_link) that names the term. A highlight shows the reader where to find help with a term. Each project decides how much to highlight, and the H rules check it. For example, they can ask for a highlight on the first mention in each section, or report a second one on the same page.

## Forward mentions

A text often mentions a term just before it explains it:

```markdown
The phone's LPDDR4 memory has 4 [channels](fwd:mem_channel), 32 banks and 32-byte rows.
A [channel](def:mem_channel) is one of the parallel lanes between the memory controller and the DRAM chips.
```

The first mention isn't the definition. A [forward mention](def:forward_mention) marks it, and promises the reader that the explanation follows. By default, it has to follow on the same page. wutt reports a forward mention without any explanation after it (O102), and one whose explanation is only on a later page (O108). A project with a planned [reading order](term:spine) can allow the second case.

A forward mention also covers plain mentions of the same term in its own paragraph. If a later paragraph uses the term before the definition, rule O109 reports it.

## Page links

An ordinary link between two pages of the docs is a [page link](def:page_link). It introduces a term if both of these are true:

- its text contains a form of the term, such as `[4 memory channels](hw/lpddr4.md)`;
- the target page defines the term, or the reader gets from there to the definition through more links.

So this works without a term link:

```markdown
The tiler spreads tiles over the 4 [memory channels](../hw/lpddr4.md) to avoid conflicts.
Tiles larger than one memory channel are split again.
```

A link whose text doesn't name the term introduces nothing. The text `[the memory layout](../hw/lpddr4.md)` doesn't tell a reader that the page explains memory channels. If a later mention relies on such a link, the diagnostic says so.

If the definition is on a page behind the target page, the reader has to follow several links to find it. Rule O104 reports that.

## Definitions

wutt checks three things about a definition:

- **Each term has one definition.** A second `def:` link to the same term is an error (R102). Change it to a term link.
- **The definition isn't too short.** The [definition block](def:definition_block) is the paragraph or list item that contains the definition site. It should have at least 12 words besides the term (D101). This finds a text such as `The [tiler](def:tiler) tiles.`, but not a long definition that is unclear.
- **Definitions don't go in circles.** wutt reports definitions that rely on each other in a cycle (D104). If two terms really need each other, define them in one paragraph. wutt then treats the definitions as made together.

A definition can use other terms if the reader knows them at that point. [Reading order](reading-order.md) explains how wutt decides what the reader knows.
