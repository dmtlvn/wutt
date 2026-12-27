# wutt

**AI agents write docs that people can't follow.** While an agent works, it learns the project's terms and makes up names of its own. Then it writes as if the reader knew them too. The explanations stay behind in the agent's conversation and reasoning, which nobody reads in full. So the docs use terms that they never explain, and no prompt reliably prevents this.

wutt is a linter that exists to solve this problem. It checks the docs against a [glossary](fwd:glossary) of the project's terms. It tells the agent, or any other writer, where a reader won't be able to follow the text. It looks for two mistakes:

- **Unexplained terms.** A page says "each channel has 8 memory banks", but not what a memory bank is or where to read about it. The facts are right, but a new reader can't use them.
- **Invented names.** An agent writes "IO queue" for a queue that the project calls the DMA queue. Nobody agreed to the new name, and a reader takes it for a second queue.

Style linters don't find these mistakes. They don't know the project's vocabulary, or what the reader has read so far.

## An example

A project keeps a [glossary](def:glossary): a folder with one short YAML file per [term](def:term). A term is a concept that the reader has to understand to follow the docs. In this example, the glossary has the terms "memory bank" and "DMA queue", and rejects the name "IO queue". Other pages explain both terms.

An agent writes this on a page about the memory system:

```markdown
Each channel has 8 memory banks, and each bank has a 32-byte row.
Tiles are loaded through the IO queue, so bank conflicts stall the IO queue.
```

wutt reports three problems, here in its compact format for agents:

```text
docs/hw/memory.md:3:20 warn O101 "memory banks" (mem_bank) is not introduced at this point.
  Summary: A storage array inside a memory channel that serves one access at a time.
  Ways out:
    - link it: [memory banks](term:mem_bank), defined at docs/hw/dram.md:3
    - or link to the page that defines it: [memory banks](dram.md)
    - or add hw/dram.md to `requires` in this page's front matter
docs/hw/memory.md:4:30 warn V101 Rejected form "IO queue". Use "DMA queue" (dma_queue).
  Way out: replace it with "DMA queue"
docs/hw/memory.md:4:68 warn V101 Rejected form "IO queue". Use "DMA queue" (dma_queue).
  Way out: replace it with "DMA queue"
```

The agent uses the agreed name, and links each term where the page first mentions it:

```markdown
Each channel has 8 [memory banks](term:mem_bank), and each bank has a 32-byte row.
Tiles are loaded through the [DMA queue](term:dma_queue), so bank conflicts stall the DMA queue.
```

Now wutt reports nothing. It never mentioned "channel" or "row", because they aren't in the glossary.

## Install and set up

wutt needs Python 3.11 or later. It isn't on PyPI yet, so install it from GitHub:

```sh
pip install git+https://github.com/dmtlvn/wutt.git
```

Then run this in the root of your repository:

```sh
wutt init --agent claude      # or codex, or antigravity
```

This creates the settings in `wutt.yaml` and an empty glossary in `docs/glossary/`. If your docs aren't in `docs/`, add `--docs` with the name of their folder.

With `--agent`, wutt also sets up two things for the agent:

- **A [skill](term:skill):** instructions that the agent loads before it works on the docs. They teach it your terms.
- **[Hooks](term:hook):** commands that the agent's program runs by itself. They check the docs after each edit and before the agent finishes.

Codex and Antigravity run the hooks only after you allow it, as [Working with agents](working-with-agents.md) explains. If you write without an agent, leave `--agent` out.

## Register your terms

Start with the 20 or 30 terms that a newcomer has to learn. This command registers one:

```sh
wutt term new dma_queue --name "DMA queue" --reject "IO queue" \
     --summary "The instruction queue that holds load, store and move instructions."
```

It writes `docs/glossary/dma_queue.yaml`, which you can also edit by hand. `dma_queue` is the [term ID](term:term_id), which stays the same when the name changes. The summary explains the term in a sentence, for reports and tooltips. `--reject` gives a name that the docs must not use. For a second name that they may use, add `--form`.

wutt finds a name in plain text if it has two or more words, is an acronym, or is a rare word. An everyday word, such as "bank", counts only where a link marks it. [Managing the glossary](managing-the-glossary.md) explains how to change that.

## Mark the terms in your pages

You mark a term with an ordinary Markdown link:

| Link | What it tells the reader |
|---|---|
| `[DMA queue](def:dma_queue)` | This paragraph explains the term. Only one place in the docs can do that. |
| `[DMA queue](term:dma_queue)` | The link leads to the explanation. |
| `[DMA queue](fwd:dma_queue)` | The explanation follows further down on this page. |

After a `def:` or `term:` link, the rest of the page can use the term without a link. [Writing with terms](writing.md) has the details.

A page can also rely on other pages. List them in its front matter, the block of settings at the top of the page:

```markdown
---
wutt:
  requires: [hw/dram.md, hw/execution.md]
---
```

wutt then assumes that the reader knows every term that those pages explain. [Reading order](reading-order.md) covers this.

## Check the docs

```sh
wutt check                       # report the problems, each with the ways to solve it
wutt check --fix                 # first repair the markup where only one repair is right
wutt scope docs/hw/memory.md:4   # list the terms that a reader knows at line 4
wutt rule O101                   # explain a rule, with examples
```

Each check is a [rule](term:rule) with a code, and `wutt check` fails only if a rule reports an error. By default, only inconsistent data is an error, such as a link to a term that doesn't exist. Rules about the writing give warnings, or are off. To make a rule mandatory, raise it to `error` in `wutt.yaml`:

```yaml
rules:
  undefined-term: error
  rejected-form: error
```

[Rules and configuration](rules.md) covers the other settings, and how to silence a false alarm. [Adopting wutt](adopting.md) shows how to run wutt in CI and how to start with docs that exist already.

## Publish the docs

A browser can't follow wutt's links. wutt comes with a plugin for MkDocs, a site generator, that turns them into ordinary links, with the summaries as tooltips. For other site generators, `wutt render` writes a copy of the docs in standard Markdown or HTML. [Publishing the docs](publishing.md) covers both.

## What wutt doesn't do

- **It doesn't find terms that nobody registered.** The hooks ask the agent to look for them in what it wrote. In other text, only a reader can find them.
- **It doesn't judge explanations.** It checks that an explanation exists and comes in time, not that it is right or clear.
- **It doesn't understand languages other than English.** In them, it misses many forms of a word and takes everyday words for terms.

wutt makes no network calls and uses no language model, so the same docs always give the same result. It is young: so far, one large set of docs uses it. [Adopting wutt](adopting.md#what-wutt-cant-do) lists all its limits, and [what may still change](adopting.md#what-may-still-change).

## Where to read next

[Getting started](getting-started.md) is a tutorial that goes through these steps with one term and two small pages. After it, follow the links in the sections above to the details you need.

To look something up, use the reference: [commands](reference/cli.md), [configuration](reference/configuration.md), [rules](reference/rules.md) and [HTML pages](reference/html.html). To add a check of your own, see [Writing rules](writing-rules.md). The [decision records](adr/README.md) explain why wutt works the way it does.
