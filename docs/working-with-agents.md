---
wutt:
  requires: [rules.md]
---
# Working with agents

A reminder helps most while the writer is still writing. If only CI runs wutt, the agent has finished and lost its context before anyone sees a problem. This page shows how to bring wutt into the work of an agent, with two things:

- **[Hooks](def:hook)** are commands that an agent's program runs by itself at set moments, such as after each edit. wutt's hooks check the docs and tell the agent what they found.
- **A [skill](def:skill)** is a set of instructions that the agent loads when a task calls for them. wutt's skill teaches the agent your terms and how to mark them.

wutt has hooks for Claude Code, Codex and Antigravity. For other programs, see [Other agents](#other-agents).

## Set up an agent

Run one of these commands in the root of your project. If you use several agents, run it once for each:

```sh
wutt init --agent claude
wutt init --agent codex
wutt init --agent antigravity
```

Claude Code then needs nothing else. The other two run a project's hooks only after you allow it:

- **Codex.** Trust the project when Codex asks. Then type `/hooks` in Codex, and approve the three hooks. After a change to a hook, Codex asks again.
- **Antigravity.** Trust the project's folder. Antigravity may also ask before the agent runs a wutt command. You can allow the command in its settings.

Start the agent in the project's folder, or in a folder below it. From a folder above the project, the hooks [miss some edits](hooks-and-skill.md#which-edits-count).

After an upgrade of wutt, run the same command again to update the hooks, and `wutt skill install` to update the skill. If you set `--command` before, add it to both.

### If wutt isn't on the PATH

The hooks and the skill run wutt, so the agent has to find it. If wutt is inside the project, for example in `.venv`, `wutt init` writes that path into the hooks. Otherwise the hooks run `wutt`, which has to be on the `PATH` of the shell that starts the agent.

To set the command yourself, use `--command` when you set up the agent. Write it as you would in a shell, with quotes if the path contains spaces:

```sh
wutt init --agent claude --command tools/venv/bin/wutt
```

If the hooks are there already, `wutt init` doesn't change their command. Edit it in the settings file of the agent instead.

Antigravity runs the commands of the agent in a sandbox, which limits the files that they can reach. If wutt is outside the project, the agent may ask you to run it without the sandbox. The sandbox doesn't limit the hooks.

## The hooks

| Hook | When it runs | What it does |
|---|---|---|
| `post-edit` | After the agent edits a file or runs a shell command | It tells the agent about errors and new warnings in the docs. wutt reports each warning once. |
| `stop` | When the agent wants to finish | It holds the agent while errors remain: the agent can't finish, and has to go on working. Then it asks the agent once to look for new terms. |

Warnings never hold an agent. Only errors do, and by default only a few rules report errors. You decide which other rules [are mandatory](rules.md#levels). The question about new terms also holds the agent, but only once, so that it can answer. The hooks never hold an agent that didn't edit the docs.

If the agent tries to finish again with exactly the same errors, wutt lets it finish and shows you the report. An agent that can't solve a problem therefore doesn't try forever.

[How the hooks and the skill work](hooks-and-skill.md) describes which edits count and what happens if a check fails.

### Looking for new terms

wutt only knows the terms in the glossary. No rule can report a name that the agent made up, or took from the code without an explanation. Only a reader can find such a name, and the agent is one.

So when an agent has written a sentence or more, the `stop` hook asks it to read the new text as a newcomer would. For each name that a newcomer wouldn't know, the agent chooses what helps the reader most:

- say it in plain words;
- use the name that the glossary already has;
- explain the name where it appears;
- register the name as a term, and define it.

At the end, the agent tells you what it registered and reworded. wutt can't tell how carefully the agent looked, so read the new entries when you review its work.

The question makes the agent work a little longer. In our tests, it took between 6 and 28 seconds in Claude Code, and 90 seconds in one test with Antigravity. To turn it off, add `--no-review` to the command of the `stop` hook:

```sh
wutt hook claude --event stop --no-review
```

## The skill

The agent always sees one line about the skill, which tells it to load the skill before it works on the docs. It reads the rest only then. The skill has two parts:

- **The conventions** are the same in every project. They say how to mark and add terms, how to look for new ones, and what to do with a [diagnostic](term:diagnostic).
- **This project** is a list that wutt writes each time the skill loads. It has the mandatory rules and every term, with the names to avoid.

So the agent uses the names of your project from the start, and doesn't invent one that a hook has to report later.

The agent decides when to load the skill. For a small edit, it may not. The hooks still find the problems, and their first report tells the agent to load the skill. You can also load it yourself, with `/wutt` in Claude Code. Or add a line to `CLAUDE.md` or `AGENTS.md`, such as "Load the wutt skill before working in docs/".

You can edit the skill, because `wutt init` never replaces an existing one. But `wutt skill install` does.

## The writing loop

With the hooks and the skill, the work on a page goes like this:

1. **Before it writes,** the agent loads the skill and learns the terms and the mandatory rules.
2. **Before each section,** it runs `wutt scope PAGE:LINE` to see which terms the reader knows there.
3. **While it writes,** it marks each explanation of a new concept with a `def:` link, and adds the [term entry](term:term_entry) with `wutt term new`.
4. **After each edit,** the `post-edit` hook reports problems. The agent applies the safe fixes and solves the rest by hand.
5. **At the end,** the `stop` hook holds the agent until no errors remain, and asks it to look for new terms.
6. **In review,** a person reads the new entries and the new [ignore markers](term:ignore_marker), which `wutt ignores` lists.

One instruction in the skill matters more than the rest. If the agent can't satisfy a rule without making the docs worse, it should stop and say why. An agent that has to pass a check may find a bad way to do it, such as a vague definition or another wrong name. The instruction gives it an honest way to finish.

## What to look for in review

The hooks help an agent to do the right thing, but an agent can still avoid the work:

| What an agent might do | What catches it |
|---|---|
| Ignore a diagnostic that it could solve | `wutt ignores`, and `wutt check --statistics` |
| Register a vague term, so that a link to an unknown ID works | Your review of the new entries. G107 reports a summary that uses the term itself. |
| Write a definition that says nothing | D101 reports a short one. Only your review finds a long one. |
| Mark every mention as a [forward mention](term:forward_mention) | O102 and O108 need a definition on the same page. O109 limits each forward mention to its paragraph. |
| Use another new name instead of a rejected one | No rule. The agent may notice it when it looks for new terms, and you in review. |
| Look for new terms carelessly, or not at all | Nothing. Its last line says what it registered and reworded. |

The hooks aren't a security boundary. An agent can still write a page in a way that they don't see, for example with a command in the background. So run wutt in CI as well, and review the docs. [Adopting wutt](adopting.md) describes both.

## Other agents

The skill uses the open Agent Skills format, which other agents read too. This command writes it to `PATH/wutt/SKILL.md`, where `PATH` is the folder in which the agent looks for skills:

```sh
wutt skill install --dir PATH
```

For an agent without skills, add the conventions to its instructions, such as `AGENTS.md`:

```markdown
## Documentation
- Docs are checked by wutt. Terms live in docs/glossary/, one YAML file per term.
  Run `wutt skill context` to see the terms, the names to avoid and the mandatory rules.
- Explain each new concept once, marked with a def link: [DMA queue](def:dma_queue).
  Elsewhere, link a term where the reader might not know it: [DMA queue](term:dma_queue).
- If a term is explained right after its first mention, mark that mention: [DMA queue](fwd:dma_queue).
- Before writing a section, run `wutt scope <page>:<line>` to see what the reader knows there.
- Before you finish, look for names in your text that a newcomer wouldn't know, above all names you made up.
  Use plain words instead, use the glossary's name, or explain and register the name.
- Add terms with `wutt term new`. Write a regex in the term's YAML file, with `examples` and `counterexamples`.
- Use ignore markers only for real false alarms. If a rule can't be satisfied without making
  the docs worse, stop and say why instead of working around it.
```

Without hooks, the agent has to run `wutt check -f agent` itself, after each page and before it finishes. Nothing then asks it to look for new terms, except its instructions.
