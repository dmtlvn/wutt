---
wutt:
  requires: [writing.md]
---
# Reading order

A reader who starts in the middle of the docs needs an explanation, or a link to one, for every term on the page. A reader who follows a path through the docs doesn't, because the earlier pages have explained the terms. This page shows how a project describes that path, and how wutt decides what a reader knows at each point.

## Which pages come first

A page lists the pages that a reader should read before it, in its front matter:

```markdown
---
wutt:
  requires: [hw/overview.md]
---
```

In an HTML page, the list goes into a meta tag: `<meta name="wutt-requires" content="hw/overview.html">`. If a page can't have front matter, for example because a program generates it, list its pages in `wutt.yaml`:

```yaml
spine:
  reference/rules.md: [rules.md]
```

Paths are relative to the docs folder. A path to a page that doesn't exist is an error (O106). Settings that wutt can't read are also an error (O112), such as YAML without a closing bracket, or a misspelled `require:`. Otherwise the page would lose its list, and nobody would notice.

Together, these lists form the [reading order](def:spine). It is a graph of the pages, with an edge from each required page to the page that requires it. The settings and the commands of wutt call it the spine. Its paths can branch and join, and some pages may have no connection to the others. A reader can start at any page that requires nothing.

`wutt spine` prints one order in which a reader can read the pages. `wutt spine --format mermaid` draws the graph.

The reading order must not have a cycle (O105). If page A needs page C, and page C needs page A, nobody can read them in order. The ordinary links between pages are a separate graph, and they can go in any direction.

## What a reader knows

For each mention of a term, wutt collects every reason why the reader may know the term. Each reason is a [justification](def:justification). There are four kinds:

| Kind | The reader knows the term because |
|---|---|
| defined | its definition site is earlier on the page, or in the same paragraph |
| linked | an earlier term link leads to the definition, or an earlier page link that names the term |
| inherited | a page that this one requires defines it, directly or through other required pages |
| announced | an earlier forward mention promises that the explanation follows |

A plain mention without any justification is the main problem that wutt looks for (O101). The diagnostic lists each [way out](term:way_out) that fits. If no page defines the term yet, the writer can define it here, or link it, or announce it with a forward mention. Otherwise the writer can link it, or require the page that defines it.

So a page that requires nothing has to introduce every term that it uses, by a definition or a link. That suits reference pages, and other pages that readers reach from a search engine. A page late in the reading order can use everything that it inherits, without a link.

## Which reasons are good enough

wutt collects all the reasons, and doesn't judge them. Each project decides which ones are good enough. For each question about them, there is a [rule](term:rule):

| Question | Rule | Default |
|---|---|---|
| Does the reader know the term at all? | O101 undefined-term | `warn` |
| May a page link introduce a term if its definition is on a page behind the target? | O104 indirect-introduction | `warn` |
| Must the explanation follow on the same page as the forward mention? | O108 forward-off-page | `warn` |
| How far does a forward mention cover plain mentions? | O109 forward-coverage | `warn`, in its paragraph |
| May a page rely on a definition several `requires` steps away? | O110 distant-inheritance | `off` |
| Should a page that uses many terms of another page require it? | O111 missing-requirement | `off`, and still a [preview rule](term:preview_rule) |
| Does the page need each page that it requires? | O107 unused-requirement | `off` |

Such a rule reports a mention only if it accepts none of the reasons. For example, a mention can inherit a term from a distant page and also have a link nearby. O110 doesn't report it, because it accepts the link.

## Seeing it

`wutt scope PAGE:LINE` shows what a reader knows at a line, and why:

```text
$ wutt scope docs/hw/execution.html
docs/hw/execution.html  requires: hw/memory.md

Known here:
  compute queue (compute_queue): defined at line 6
  DMA queue (dma_queue): defined at line 7
  memory bank (mem_bank): term link at line 8

Not known yet (define it, link it, mark it fwd:, or require its page):
  kind (dma_kind): The DMA instruction field that selects load, store or move. [no definition site]
  memory channel (mem_channel): One of the parallel lanes between the memory controller and the DRAM chips. [no definition site]
```

Writers, and agents above all, can run it before they start a section.
