---
wutt:
  requires: [index.md]
---
# Getting started

This tutorial sets up wutt in a small project, registers one term, and works through the problems wutt reports. The example is the documentation of a compiler for a neural processing unit (NPU), but nothing in wutt is specific to it.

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

Each term in the glossary has a [term entry](def:term_entry): a YAML file that gives the term's name, explains it in a sentence, and lists other wordings for it. The file name, without `.yaml`, is the [term ID](def:term_id). Links name terms by their ID, so the ID stays the same when the wording changes.

Create `docs/glossary/dma_queue.yaml`:

```yaml
name: DMA queue
summary: The instruction queue that holds data-movement instructions such as load, store and move.
```

These are the only two required fields. `name` is the wording the docs should use. `summary` is a one-sentence explanation for tooltips and the generated glossary page. It doesn't replace an explanation in the docs.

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

Each entry is a [diagnostic](def:diagnostic): one problem at one place, with the code and name of the rule that found it, a message, and the ways out. Both diagnostics here are warnings, so the check still succeeds. The project decides which rules are errors, and [Rules and configuration](rules.md) explains how.

Each rule has its own documentation, which `wutt rule O101` prints.

## Fix it

Nothing explains the DMA queue yet, so the first way out is the right one: explain it here, and mark the explanation.

```markdown
# Execution model

The NPU takes instructions from two queues. The [DMA queue](def:dma_queue) holds
data-movement instructions (load, store and move), and the compute queue holds arithmetic.

Loads wait in the DMA queue until a memory bank is free.
```

A `def:` link marks the [definition site](def:definition_site) of a term: the one place in the docs where the term is explained. Both diagnostics go away. The later mention on line 6 needs no markup, because the page has already explained the term.

## Use the term on another page

Create `docs/memory.md`, which mentions the DMA queue without explaining it:

```markdown
# Memory

Each load waits in the DMA queue.
```

```text
docs/memory.md:3:24: warn O101 undefined-term: "DMA queue" (dma_queue) is not introduced at this point.
    Summary: The instruction queue that holds data-movement instructions such as load, store and move.
    Ways out:
      - link it: [DMA queue](term:dma_queue), defined at docs/execution.md:3
      - or link to the page that defines it: [DMA queue](execution.md)
      - or add execution.md to `requires` in this page's front matter
0 errors, 1 warning (2 pages, 1 term)
```

The ways out are different now, because a definition exists. A [term link](def:term_link), `[DMA queue](term:dma_queue)`, points the reader to the explanation. So does an ordinary link to the page, as long as its text names the term. The third way says something about the structure of the docs: a reader of the memory page has already read the execution page.

```markdown
---
wutt:
  requires: [execution.md]
---
# Memory

Each load waits in the DMA queue.
```

Now the memory page inherits every term the execution page defines. [Reading order](reading-order.md) covers this in detail. `wutt scope` shows what a reader knows at any point of a page, and why:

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

A wording listed under `reject` is a [rejected form](def:rejected_form). Every use of it in the docs is reported. If a page says "Stores also go through the IO queue.", the check reports:

```text
docs/execution.md:7:28: warn V101 rejected-form: Rejected form "IO queue". Use "DMA queue" (dma_queue). [unsafe fix]
    Way out: replace it with "DMA queue"
```

`[unsafe fix]` means wutt can make the replacement itself, but the result might be wrong. The match could be a false alarm, or the sentence could need other changes. So `wutt check --fix` leaves it alone, and the fix only runs when asked for explicitly:

```sh
wutt check --fix --unsafe-fixes
```

Fixes that only touch markup, and so can't change what the reader sees, run with `--fix` alone. [Rules and configuration](rules.md) explains the difference between a [safe fix](term:safe_fix) and an [unsafe fix](term:unsafe_fix).

## Read the result

wutt's links aren't web links, so a plain Markdown viewer can't follow them. GitHub, for example, shows `[DMA queue](def:dma_queue)` as the plain words "DMA queue". The page stays readable, but the links only work in a rendered copy.

`wutt render` writes a copy of the docs as standard Markdown or HTML:

```sh
wutt render --out build/docs
```

In the copy, definitions become `<dfn>` elements with the summary as a tooltip, and term links become ordinary links to the definition. A generated `glossary.md` lists every term.

If you build a site with MkDocs, the wutt plugin does the same without a copy. [Publishing the docs](publishing.md) covers both.

## Next

[Writing with terms](writing.md) explains how wutt finds terms in a page, and how to mark them.
