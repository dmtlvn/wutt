# wutt

wutt is a linter for documentation. It checks the docs against a [glossary](fwd:glossary) of the project's terms, and reminds the writer, often an AI agent, where a reader is likely to stumble. Two failures in agent-written docs motivated it:

- **Unexplained terms.** An agent finishes a task and writes down what it learned: "memory has 4 channels with 32 banks each, and each bank has a 32-byte row." The page never says what a channel, a bank or a row is. The facts are right, but a new reader can't use them.
- **Invented names.** An agent coins a name, such as "IO queue" for a queue that moves data between on-chip memories, and uses it on every page. "IO" suggests input and output to the host, which is wrong, and nobody agreed to the name.

Style linters don't catch either failure, because both depend on the project's own vocabulary and on the order in which a reader meets it.

## How it works

The project keeps a [glossary](def:glossary): a folder with one short YAML file per [term](def:term). A term is any concept the reader has to understand to follow the docs, such as "DMA queue" or "memory bank". Each file gives the term an ID, a name, a one-sentence summary, its synonyms, and the wordings that must not be used for it.

The pages mark terms with ordinary Markdown links: `[DMA queue](def:dma_queue)` where the term is explained, and `[DMA queue](term:dma_queue)` where it is used. A page can also say which pages a reader should have read before it. With that, wutt checks things like these:

- a term is explained, or at least linked, before a reader meets it unexplained;
- names the maintainers rejected, such as "IO queue", don't come back;
- the [reading order](term:spine) has no cycles, and no definitions go in circles;
- the glossary itself is consistent.

Each check is a [rule](term:rule) with its own code, and each project decides how strict each rule is. wutt is a reminder tool rather than a gate. There is no single correct way to write English, so by default only inconsistent data is an error, such as a link to a term that doesn't exist. Everything about writing style is a warning, or switched off, until the maintainers make it mandatory.

## An example

An agent writes this on a page about the memory system:

```markdown
Memory has 4 channels with 32 banks each, and each bank has a 32-byte row.
Tiles are loaded through the IO queue, so bank conflicts stall the IO queue.
```

wutt reports, in the compact format it uses for agents:

```text
docs/hw/memory.md:7:31 warn O101 "banks" (mem_bank) is not introduced at this point.
  Summary: A storage array inside a memory channel that serves one access at a time.
  2 more mentions on this page.
  Ways out:
    - define it here: [banks](def:mem_bank), followed by an explanation
    - or mark it [banks](fwd:mem_bank) if it is explained further down
    - or link it: [banks](term:mem_bank), which points at the glossary page until it is defined
docs/hw/memory.md:8:30 warn V101 Rejected form "IO queue". Use "DMA queue" (dma_queue).
  Way out: replace it with "DMA queue"
docs/hw/memory.md:8:68 warn V101 Rejected form "IO queue". Use "DMA queue" (dma_queue).
  Way out: replace it with "DMA queue"
```

The agent writes the missing explanation of memory banks and replaces the rejected name. wutt doesn't notice "channels" or "row", because those are everyday words that a project has to opt into (see [Writing with terms](writing.md)).

## What wutt doesn't do

- **It doesn't judge definitions.** It checks that an explanation exists and comes first, not that it is correct or clear. That is still a job for review.
- **It only knows registered terms.** A concept that nobody put in the glossary is invisible to `wutt check`. An agent's [hooks](term:hook) make up for it: they ask the agent to look for new names in what it wrote before it finishes.
- **It isn't a site generator.** A plugin makes the links work on a MkDocs site, and `wutt render` turns the markup into standard Markdown or HTML for any other generator, or for a plain viewer.
- **It makes no network calls and uses no language model.** The same docs always produce the same result.

## Status

wutt is young, and has been used on one large set of docs so far. It checks Markdown and HTML pages with the rules listed in the [rules reference](reference/rules.md). The [decision records](adr/README.md) explain why wutt works the way it does.

## Where to read next

The pages of this documentation form a small reading order of their own. Start with [Getting started](getting-started.md), then [Writing with terms](writing.md). After that, the path splits: [Reading order](reading-order.md) explains how wutt decides what a reader already knows, and [Managing the glossary](managing-the-glossary.md) covers [term entries](term:term_entry) in depth. Both lead to [Rules and configuration](rules.md). From there, read whichever of these you need:

- [Working with agents](working-with-agents.md): hooks, the skill, and the writing loop;
- [Adopting wutt](adopting.md): existing doc sets, CI and pre-commit;
- [Publishing the docs](publishing.md): a site with working links, tooltips and a glossary page;
- [Writing rules](writing-rules.md): how to add a rule for a question of your own.

Reference pages, for looking things up: [rules](reference/rules.md), [commands](reference/cli.md), [configuration](reference/configuration.md) and [HTML pages](reference/html.html).
