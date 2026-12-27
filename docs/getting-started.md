---
wutt:
  requires: [index.md]
---
# Getting started

In this tutorial, you set up wutt in a small project, register one term, and solve the problems that wutt reports. The example is the documentation of a compiler for a neural processing unit (NPU), but wutt works the same for any subject.

## Install

wutt needs Python 3.11 or later. It isn't on PyPI yet, so install it from GitHub:

```sh
pip install git+https://github.com/dmtlvn/wutt.git
```

## Set up a project

In the root of your repository, run:

```sh
wutt init
```

This creates `wutt.yaml`, the project configuration, and an empty `docs/glossary/` folder. By default, wutt expects the pages in `docs/`, in Markdown or HTML.

## Register a term

Each term in the glossary has a [term entry](def:term_entry). This is a YAML file that gives the name of the term, explains it in a sentence, and lists other wordings for it. The file name, without `.yaml`, is the [term ID](def:term_id). Links use this ID, so they still work when the wording changes.

Create `docs/glossary/dma_queue.yaml`:

```yaml
name: DMA queue
summary: The instruction queue that holds data-movement instructions such as load, store and move.
```

An entry needs only these two fields. `name` is the wording that the docs should use. `summary` explains the term in one sentence, for tooltips and for a glossary page that wutt can generate. It doesn't replace an explanation in the docs.

## Write a page and check it

Create `docs/execution.md`:

```markdown
# Execution model

Loads wait in the DMA queue until a memory bank is free.
```

Then run the check:

```sh
wutt check
```

```text
docs/execution.md:3:19: warn D103 missing-definition: 'dma_queue' has no definition site anywhere in the docs.
    Way out: define it where it belongs: [DMA queue](def:dma_queue), followed by an explanation
docs/execution.md:3:19: warn O101 undefined-term: "DMA queue" (dma_queue) is not introduced at this point.
    Summary: The instruction queue that holds data-movement instructions such as load, store and move.
    Ways out:
      - define it here: [DMA queue](def:dma_queue), followed by an explanation
      - or mark it [DMA queue](fwd:dma_queue) if it is explained further down
      - or link it: [DMA queue](term:dma_queue), which points at the glossary page until it is defined
0 errors, 2 warnings (1 page, 1 term)
```

Each report is a [diagnostic](def:diagnostic): one problem at one place. It has the code and the name of the [rule](term:rule) that found the problem, and a message. Then come the [ways out](def:way_out). A way out is a change that would solve the problem, and often there are several, because only the writer knows which one is right.

Both diagnostics here are warnings, so the check still succeeds. Each project decides which rules report errors, as [Rules and configuration](rules.md) explains. `wutt rule O101` prints the documentation of a rule.

## Fix it

Nothing explains the DMA queue yet. So the first way out of the second diagnostic is the right one: explain the term here, and mark the explanation.

```markdown
# Execution model

The NPU takes instructions from two queues. The [DMA queue](def:dma_queue) holds
data-movement instructions (load, store and move), and the compute queue holds arithmetic.

Loads wait in the DMA queue until a memory bank is free.
```

A `def:` link marks the [definition site](def:definition_site) of a term: the one place where the docs explain it. Now wutt reports nothing. Line 6 uses the term again, and needs no link, because the page has already explained it.

## Use the term on another page

Create `docs/memory.md`, which uses the term without an explanation:

```markdown
# Memory

Each load waits in the DMA queue.
```

The check now reports:

```text
docs/memory.md:3:24: warn O101 undefined-term: "DMA queue" (dma_queue) is not introduced at this point.
    Summary: The instruction queue that holds data-movement instructions such as load, store and move.
    Ways out:
      - link it: [DMA queue](term:dma_queue), defined at docs/execution.md:3
      - or link to the page that defines it: [DMA queue](execution.md)
      - or add execution.md to `requires` in this page's front matter
0 errors, 1 warning (2 pages, 1 term)
```

The ways out are different now, because a definition exists:

- A [term link](def:term_link), `[DMA queue](term:dma_queue)`, leads the reader to the place where the docs explain the term.
- An ordinary link to the page does the same, if its text names the term.
- `requires` says that a reader of the memory page has already read the execution page.

Here, the third way fits best:

```markdown
---
wutt:
  requires: [execution.md]
---
# Memory

Each load waits in the DMA queue.
```

Now the memory page inherits every term that the execution page defines. [Reading order](reading-order.md) explains this in detail. `wutt scope` shows what a reader knows at any point of a page, and why:

```text
$ wutt scope docs/memory.md
docs/memory.md  requires: execution.md

Known here:
  DMA queue (dma_queue): inherited from execution.md
```

## Reject a bad name

Suppose an agent starts calling the DMA queue the "IO queue". Add the wrong name to the entry:

```yaml
name: DMA queue
summary: The instruction queue that holds data-movement instructions such as load, store and move.
reject: [IO queue]
```

A wording under `reject` is a [rejected form](def:rejected_form), and wutt reports every use of it in the docs. Add the sentence "Stores also go through the IO queue." to the execution page, and run the check:

```text
docs/execution.md:7:28: warn V101 rejected-form: Rejected form "IO queue". Use "DMA queue" (dma_queue). [unsafe fix]
    Way out: replace it with "DMA queue"
```

`[unsafe fix]` means that wutt can replace the name itself, but the result may be wrong. The match could be a false alarm, or the sentence could need other changes. So `wutt check --fix` leaves it alone, unless you ask for such fixes too:

```sh
wutt check --fix --unsafe-fixes
```

`--fix` alone applies only fixes that change markup, and not the words that the reader sees. [Rules and configuration](rules.md) explains the difference between a [safe fix](term:safe_fix) and an [unsafe fix](term:unsafe_fix).

## Read the result

wutt's links aren't web links, so a plain Markdown viewer can't follow them. GitHub, for example, shows `[DMA queue](def:dma_queue)` as the plain words "DMA queue". A reader can still read the page, but can't follow the links.

`wutt render` writes a copy of the docs in standard Markdown or HTML, in which the links work:

```sh
wutt render --out build/docs
```

In the copy, each definition shows the summary as a tooltip, and each term link is an ordinary link to the definition. The page `glossary.md` lists every term.

If you build a site with MkDocs, the MkDocs plugin of wutt does the same without a copy. [Publishing the docs](publishing.md) covers both.

## Next

[Writing with terms](writing.md) explains how wutt finds terms in a page, and how to mark them.
