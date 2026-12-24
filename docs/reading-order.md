---
wutt:
  requires: [writing.md]
---
# Reading order

A reader who lands in the middle of the docs needs every term explained or linked on the page in front of them. A reader who follows a path through the docs doesn't: they already know what the earlier pages explained. This page covers how a project describes that path, and how wutt decides what a reader knows at each point of a page.

## Requires

A page lists the pages a reader should have read before it, in its front matter:

```markdown
---
wutt:
  requires: [hw/overview.md]
---
```

In an HTML page, the same list goes in a meta tag: `<meta name="wutt-requires" content="hw/overview.html">`. Pages that can't carry metadata, such as generated ones, can be listed in `wutt.yaml` instead:

```yaml
spine:
  reference/rules.md: [rules.md]
```

Paths are relative to the docs folder. A path to a page that doesn't exist is an error (O106). So is front matter that wutt can't read, such as YAML with a missing bracket or a misspelt `require:` (O112): without it, the page would silently lose the pages it requires.

Together, these lists form the [reading order](def:spine) of the docs: a graph with one node per page, and an edge from each required page to the page that requires it. wutt and its configuration call this graph the spine. Paths through it can branch and join, and some pages may sit in parts of the graph that don't connect to the rest. A page that requires nothing is where a reader can start. `wutt spine` prints one order in which the pages can be read, and `wutt spine --format mermaid` draws the graph.

The reading order must not have cycles. If reading A, then B, then C sends the reader back to A, then A gains nothing from C, and the structure is wrong, however natural it felt to write (O105). Links between pages are a separate graph, and they can point anywhere, including back to earlier pages.

## What a reader knows

At each mention of a term, wutt collects every reason the reader might already know it. Each reason is a [justification](def:justification), and there are four kinds:

| Kind | The reader knows the term because |
|---|---|
| defined | its definition site is earlier on the page, or in the same paragraph |
| linked | an earlier term link, or an earlier page link that names it, offers the definition |
| inherited | it is defined on a page this one requires, directly or through other required pages |
| announced | an earlier forward mention promises that its explanation follows |

A [plain mention](term:plain_mention) without any justification is the central problem wutt looks for (O101). The diagnostic lists every way out: define the term here, link it, link to the page that defines it, mark the mention as a forward mention, or require the defining page.

So a page that requires nothing has to introduce every term it uses, by definition or by link. Reference pages and other pages that readers reach from a search engine work like that. A page deep in the reading order can use everything it inherits without a single link.

## Judging the justifications

wutt records justifications without judging them. Whether a justification is good enough is a question for the project, and each question is a rule:

| Question | Rule | Default |
|---|---|---|
| Is the term known at all? | O101 undefined-term | warn |
| May a page link introduce a term whose definition is beyond the link's target? | O104 indirect-introduction | warn |
| Must a forward mention be resolved on the same page? | O108 forward-off-page | warn |
| How far may a forward mention reach in plain text? | O109 forward-coverage | warn, within its paragraph |
| May a page rely on a definition several requires steps away? | O110 distant-inheritance | off |
| Should a page that leans on another page's terms require it? | O111 missing-requirement | off, preview |
| Does each required page actually contribute terms? | O107 unused-requirement | off |

A rule that judges justifications fires only when none of a mention's justifications are acceptable to it. A mention that is inherited from a distant page and also linked nearby doesn't fire O110, because the link is a justification O110 accepts.

## Seeing it

`wutt scope PAGE:LINE` shows what a reader knows at a line, and how:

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

It is meant for writers, and especially for agents, to run before they start a section.
