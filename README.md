<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/logo-dark.png">
    <img src="docs/assets/logo-light.png" width="128" alt="The wutt logo: a drawing of a baffled, frowning face above the word WUTT and two question marks">
  </picture>
</p>

----

**AI agents write docs that people can't follow.** While an agent works, it learns the project's terms and makes up names of its own. Then it writes as if the reader knew them too. The explanations stay behind in the agent's conversation and reasoning, which nobody reads in full. So the docs use terms that they never explain, and no prompt reliably prevents this.

wutt is a linter that exists to solve this problem. It catches unexplained terms and invented names in documentation, while the agent is still writing it.

For example, an agent finishes a task and writes down what it learned:

```markdown
Each channel has 8 memory banks, and each bank has a 32-byte row.
Tiles are loaded through the IO queue, so bank conflicts stall the IO queue.
```

The facts are right, but a new reader asks "wut?", which is where the name comes from. The page doesn't say what a memory bank is or where to read about it. And the agent made up the name "IO queue" for something that the project calls the DMA queue. Style linters can't see either problem. They don't know the project's vocabulary, or what the reader has read so far.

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

This sets up Claude Code, Codex or Antigravity with three things:

- a hook that reports problems after each edit;
- a hook that keeps the agent from finishing while errors remain;
- a skill that teaches the agent your terms before it writes.

Other agents can use the skill and the command line. [Working with agents](docs/working-with-agents.md) has the details.

## What it checks

- The docs explain a term, or at least link it, before the reader needs it.
- Nobody uses a name that the maintainers have rejected.
- The reading order of the pages has no cycles, and definitions don't go in circles.
- The glossary itself is consistent.

By default, only inconsistent data is an error, such as a link to a term that doesn't exist. Rules about writing give warnings, or are off, until you make them mandatory. The [rules reference](docs/reference/rules.md) lists every rule, and you can add your own.

## What it doesn't do

- **It doesn't find terms that nobody registered.** Its hooks ask the agent to look for them in what it wrote. In other text, only a reader can find them.
- **It doesn't judge explanations.** It checks that an explanation exists and comes in time, not that it is right or clear.
- **It isn't a site generator.** GitHub shows its links as plain text. They work on a site that you build with MkDocs, or from the copy of the docs that `wutt render` writes. [Publishing the docs](docs/publishing.md) explains both.
- **It understands only English.**

[Adopting wutt](docs/adopting.md#what-wutt-cant-do) has the full list. wutt makes no network calls and uses no language model, so the same docs always give the same result.

## Status

wutt is young: so far, one large set of docs uses it. Any release may still change `wutt render`, the `highlight` link style and the interface for your own rules. [Adopting wutt](docs/adopting.md#what-may-still-change) says what to expect from the rest.

The [documentation](https://dmtlvn.github.io/wutt/) covers everything else. The [decision records](docs/adr/README.md) explain the design, and [CONTRIBUTING.md](CONTRIBUTING.md) explains how to work on wutt.

## License

[MIT](LICENSE), except for the list of English words in `wutt/data`. That comes from [wordfreq](https://github.com/rspeer/wordfreq) and is under [CC BY-SA 4.0](wutt/data/README.md).
