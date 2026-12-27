<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-dark.png">
    <img src="docs/assets/logo-light.png" width="128" alt="The wutt logo: a drawing of a baffled, frowning face above the word WUTT and two question marks">
  </picture>
</p>

----

**A linter that catches unexplained terms and invented names in documentation, while an AI agent is still writing it.**

An agent finishes a task and writes down what it learned:

```markdown
Each channel has 8 memory banks, and each bank has a 32-byte row.
Tiles are loaded through the IO queue, so bank conflicts stall the IO queue.
```

The facts are right, but a new reader asks "wut?", which is where the name comes from. The page doesn't say what a memory bank is or where to read about it, and "IO queue" is a name the agent made up for something the project calls the DMA queue. Style linters can't see either problem, because both depend on the project's own vocabulary and on what the reader has read so far.

wutt checks the docs against a glossary, a folder with one small YAML file per term. It reports, in a form an agent can act on:

```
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

## Try it

wutt needs Python 3.11 or later. It isn't on PyPI yet, so install it from GitHub:

```sh
pip install git+https://github.com/dmtlvn/wutt.git
```

Then, in your project:

```sh
wutt init                      # creates wutt.yaml and docs/glossary/
wutt term new dma_queue --name "DMA queue" --reject "IO queue" \
     --summary "The instruction queue that holds load, store and move instructions."
wutt check
```

[Getting started](docs/getting-started.md) goes through a first project step by step.

## With an agent

```sh
wutt init --agent claude      # or codex, or antigravity
```

This sets up Claude Code, Codex or Antigravity with a hook that reports problems after each edit, a hook that holds the agent while errors remain, and a skill that teaches it your terms before it writes. Other agents can use the skill and the command line. [Working with agents](docs/working-with-agents.md) has the details.

## What it checks

- A term is explained, or at least linked, before the reader meets it.
- Names the maintainers rejected don't come back.
- The reading order has no cycles, and no definitions go in circles.
- The glossary itself is consistent.

By default, only inconsistent data is an error, such as a link to a term that doesn't exist. Everything about writing is a warning until you make it mandatory. The [rules reference](docs/reference/rules.md) lists every rule, and you can add your own.

## What it doesn't do

- **It only knows terms in the glossary.** `wutt check` can't see a concept that nobody registered. For that, its hooks ask the agent to look for new names in what it wrote before it finishes.
- **It can't tell a good explanation from a bad one.** It checks that one exists and comes in time.
- **It doesn't read every Markdown dialect.** It knows MkDocs admonitions, content tabs and HTML blocks, but not what other extensions, macros or included files add.
- **It isn't a site generator.** Its links work on a MkDocs site, through the plugin that comes with wutt, and elsewhere after `wutt render` writes a standard copy of the docs. GitHub shows them as plain text. [Publishing the docs](docs/publishing.md) explains both.

It makes no network calls and uses no language model, so the same docs always give the same result.

## Status

wutt is young and has been used on one large set of docs so far. Any release may still change `wutt render`, the `highlight` link style and the interface for your own rules. [Adopting wutt](docs/adopting.md#what-may-still-change) says what to expect from the rest.

The [documentation](https://dmtlvn.github.io/wutt/) covers everything else, the [decision records](docs/adr/README.md) explain the design, and [CONTRIBUTING.md](CONTRIBUTING.md) explains how to work on wutt.

## License

[MIT](LICENSE), except for the list of English words in `wutt/data`. That comes from [wordfreq](https://github.com/rspeer/wordfreq) and is under [CC BY-SA 4.0](wutt/data/README.md).
