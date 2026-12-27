# Commands

This page describes every command of wutt, with its options, its output and its exit codes.

| Command | What it does |
|---|---|
| [`wutt check`](#wutt-check) | Check the docs, and fix them |
| [`wutt rule`](#wutt-rule) | Show or test [rules](term:rule) |
| [`wutt config`](#wutt-config) | Show the settings in effect, or the JSON Schemas |
| [`wutt scope`](#wutt-scope) | Show what a reader knows at a point in a page |
| [`wutt ignores`](#wutt-ignores) | List every [ignore marker](term:ignore_marker) |
| [`wutt spine`](#wutt-spine) | Show the [reading order](term:spine) |
| [`wutt term`](#wutt-term) | Show, add, rename or deprecate terms |
| [`wutt plugin`](#wutt-plugin) | Register the [plugins](term:plugin) that wutt may run |
| [`wutt render`](#wutt-render) | Write the docs as standard Markdown or HTML |
| [`wutt export`](#wutt-export) | Export the terms and links as JSON |
| [`wutt init`](#wutt-init) | Set up a project |
| [`wutt skill`](#wutt-skill) | Show or install the agent [skill](term:skill) |
| [`wutt hook`](#wutt-hook) | Answer the [hooks](term:hook) of Claude Code, Codex and Antigravity |

## What all commands share

**The project.** A command looks for `wutt.yaml` in the current folder, and then in the folders above it. To name the file yourself, use `--config PATH`, or `-c PATH`. `wutt init`, `wutt plugin` and `wutt hook` don't have this option.

**Paths.** Paths in the output are relative to the folder that holds `wutt.yaml`.

**Help.** `--help` after any command lists its options. `wutt --version` prints the version.

**Exit codes.** 0 means that the command did its work. 2 means that it couldn't, for example because an option is wrong, `wutt.yaml` is invalid, or the docs folder doesn't exist. Some commands also use 1, as described below.

**Quoted text.** The output often repeats a part of your docs, such as a link target or the summary of a term. wutt shows line breaks and invisible characters in that part as escapes such as `\n`, and shortens a very long part in the middle. Only JSON output and `wutt check --diff` have the exact text.

## wutt check

Checks the docs against the [glossary](term:glossary), and reports each problem as a [diagnostic](term:diagnostic).

```sh
wutt check [PATHS...] [OPTIONS]
```

| Option | Effect |
|---|---|
| `--fix` | Apply every [safe fix](term:safe_fix), then report what is left. One fix can make another possible, so wutt repeats this up to 10 times. |
| `--unsafe-fixes` | With `--fix` or `--diff`, include each [unsafe fix](term:unsafe_fix) too |
| `--diff` | Print the first round of fixes as a diff, and change nothing |
| `--select RULES` | Run only these rules |
| `--extend-select RULES` | Run these rules too |
| `--ignore RULES` | Don't run these rules |
| `--output-format FORMAT`, `-f FORMAT` | `text` (the default), `agent`, `json` or `github` |
| `--statistics` | Count the diagnostics and the ignored diagnostics of each rule, instead of listing them |
| `--exit-zero` | Exit with 0 even if there are errors. It has no effect with `--diff`. |

`RULES` is a code, a name or a category. For several, separate them with commas or repeat the option.

`PATHS` are files or folders. They limit what wutt reports and fixes, but wutt always reads all the docs, because some rules need every page. wutt names a path on standard error and skips it if it has no page and no [term entry](term:term_entry). An image is an example, or a page that `exclude` in `wutt.yaml` leaves out.

`--fix` leaves a file alone if it is outside the project, behind a [symlink](configuration.md#symlinks).

| Exit code | Meaning |
|---|---|
| 0 | There are no errors. There may be warnings. With `--diff`, there are no fixes, but there may be errors. |
| 1 | There is at least one error. With `--diff`, there is at least one fix. |
| 2 | wutt couldn't check the docs. Besides the reasons above, a path may not exist, or `PATHS` leaves nothing to check. Or a rule of your own failed, or you haven't [registered](#wutt-plugin) a plugin. |

### Output formats

- **`text`** lists the diagnostics by file, each with its [ways out](term:way_out). The last line counts the problems, pages and terms.
- **`agent`** lists errors first, then warnings, each with its ways out. It shows at most 20.
- **`github`** prints workflow commands, which GitHub shows as notes on the changed lines.
- **`json`** is for programs, as described next.

### The JSON of wutt check

The output is an object:

| Key | Meaning |
|---|---|
| `version` | The version of this format, now 1 |
| `pages`, `terms` | How many pages and terms wutt read |
| `diagnostics` | The list of problems |

Each diagnostic has these keys:

| Key | Meaning |
|---|---|
| `code`, `name` | The rule, such as `V101` and `rejected-form` |
| `level` | `error` or `warn` |
| `file`, `line`, `col` | Where the problem is |
| `term` | The [term ID](term:term_id), or `null` |
| `message` | What is wrong |
| `details` | A list of further lines, such as the summary of the term |
| `ways_out` | A list of ways out |
| `fix` | `null`, or an object with a `class`, which is `safe` or `unsafe`, and a list of `edits` |
| `fingerprint` | An ID for the problem. It stays the same if the problem only moves to another line, and changes with the text around the problem. |

Each edit replaces the text from `line` and `col` up to, but not including, `end_line` and `end_col` with `replacement`.

Lines and columns count from 1. A column counts characters, not bytes. A byte-order mark at the start of a file doesn't count.

The version goes up when wutt removes something from the JSON or changes its meaning. It stays the same when wutt adds something, so a program should ignore keys that it doesn't know.

## wutt rule

Shows what a rule checks, lists all rules, or tests them.

```sh
wutt rule CODE-OR-NAME            # one rule: its documentation, and its settings in this project
wutt rule --all [--format FORMAT] # every rule
wutt rule [CODE-OR-NAME] --test   # run the examples of one rule, or of every rule
```

| Option | Effect |
|---|---|
| `--all` | List every rule, with its [level](term:level) here and its default level |
| `--format FORMAT` | With `--all`: `table` (the default), or `md`, which writes the [rules reference](rules.md) |
| `--test` | Run the examples in the documentation of the rule as tests |

With `--test`, the exit code is 1 if an example fails. It is also 1 if a rule has no example that must fail, or none that must pass.

## wutt config

### wutt config show

Lists every rule with its level, and says where the level comes from. It shows the options that differ from their defaults.

```sh
wutt config show [PAGE]
```

With a page, it applies the settings under `per-file-rules` for that page.

### wutt config schema

Prints a JSON Schema for `wutt.yaml`. It covers every rule with its options, including the project's own rules. An editor that knows JSON Schema can use it to check and complete the file.

```sh
wutt config schema [--glossary]
```

With `--glossary`, it prints the schema of a term entry instead.

## wutt scope

Lists the terms that a reader knows at a line, each with the [justification](term:justification) that wutt found. Below them, it lists the terms that the reader doesn't know yet, and where the docs define them.

```sh
wutt scope PAGE[:LINE]
```

Without a line, it describes the end of the page. [Reading order](../reading-order.md#seeing-it) has an example.

## wutt ignores

Lists every ignore marker for a review, with what it ignores, its comment, and the text that it covers.

```sh
wutt ignores [PATHS...]
```

`PATHS` works as in [`wutt check`](#wutt-check).

## wutt spine

Prints the reading order of the pages.

```sh
wutt spine [--format FORMAT]
```

| Format | Output |
|---|---|
| `list` (the default) | One order in which a reader can read the pages, with the pages that each one requires |
| `mermaid` | The graph in the language of Mermaid, which GitHub and other programs show as a drawing |
| `json` | An object with `pages`, a list sorted by path, and `requires`, a list of pairs. Each pair has a page and a page that it requires. |

If the reading order has a cycle, `list` can't print one, and exits with 2.

## wutt term

### wutt term list

Lists every term with the file of its entry.

```sh
wutt term list [--undetected]
```

With `--undetected`, it lists only the terms that wutt doesn't look for in plain text. For each one, it gives the reason, and how often the docs use the word without a link.

### wutt term show

Prints the entry of a term, its [definition site](term:definition_site), and how often each page mentions and highlights it.

```sh
wutt term show ID-OR-FORM
```

It finds a term by its ID, by a form, or by a [rejected form](term:rejected_form).

### wutt term new

Writes a new term entry, and never replaces one.

```sh
wutt term new ID --name TEXT --summary TEXT [--form TEXT]... [--reject TEXT]...
```

| Argument | Meaning |
|---|---|
| `ID` | The term ID, from lower-case letters, digits, `_`, `.` and `-` |
| `--name` | The name of the term |
| `--summary` | One or two sentences that explain the term without using it |
| `--form` | Another wording that the docs may use. Repeat it for each one. |
| `--reject` | A wording that the docs must not use. Repeat it for each one. |

To add a regular expression, edit the file of the entry.

### wutt term rename

Changes a term ID in the glossary and in every `def:`, `term:` and `fwd:` link.

```sh
wutt term rename OLD NEW
```

If wutt can't update a link, for example because its ID has a backslash in it, wutt names the line and exits with 1.

### wutt term deprecate

Retires a term.

```sh
wutt term deprecate ID [--by NEW]
```

It sets `deprecated` in the entry to `true`, or with `--by` to the ID of the term that replaces this one.

## wutt plugin

wutt runs a plugin only after you have [registered](../writing-rules.md#registering-a-plugin) it on your computer.

```sh
wutt plugin add PATH [--yes]      # register a plugin, or its new version
wutt plugin list                  # list the registered plugins, and say which have changed since
wutt plugin remove PATH           # stop running a plugin
```

`PATH` is a Python file, or a folder with an `__init__.py`.

- **`add`** shows the files, or what has changed in them since the last time, and asks. `--yes`, or `-y`, answers for you, for example in CI. Without an answer, `add` registers nothing and exits with 1.
- **`remove`** deletes every copy that came from `PATH`, and leaves your own file alone.

wutt runs copies of the plugins. They are in the folder `plugins` inside wutt's own folder:

| System | wutt's own folder |
|---|---|
| macOS | `~/Library/Application Support/wutt` |
| Linux | `~/.config/wutt` |
| Windows | `%APPDATA%\wutt` |

## wutt render

Writes a copy of the docs in which every link is an ordinary one. This command is unstable: any release may change what it writes.

```sh
wutt render [--out DIR]
```

`--out DIR`, or `-o DIR`, sets the folder of the copy. The default is `build/docs`.

| In the docs | In the copy |
|---|---|
| A `def:` link | `<dfn id="term-ID" title="summary">text</dfn>` |
| A `term:` or `fwd:` link | A link to the definition, with the summary as its title. With `term-style: highlight`, a `<span class="term">`. |
| A link to an unknown ID | The text of the link |

The copy leaves out the glossary folder. Instead, it has a page `glossary.md` that lists every term, with its summary and the place of its definition. If all your docs are HTML, the page is `glossary.html`. If the docs already have a page with that name, the new one is `_glossary.md` or `_glossary.html`.

Each run replaces `DIR`. wutt stops with exit code 2 and changes nothing in these cases:

- `DIR` holds files that wutt didn't write.
- `DIR` contains the docs or overlaps with them.
- A [symlink](configuration.md#symlinks) in the docs leads out of the project.

A MkDocs site doesn't need this command. There, wutt [does the same during the build](../publishing.md).

## wutt export

Prints the glossary and the graphs of the docs as JSON, for other programs.

```sh
wutt export json [--out FILE]
```

`--out FILE`, or `-o FILE`, writes to a file instead of the terminal.

| Key | Meaning |
|---|---|
| `version` | The version of this format. It works like the one of [`wutt check`](#the-json-of-wutt-check). |
| `terms` | An object with every term by its ID. Each has the fields of its entry: `name`, `summary`, `forms`, `reject` and `deprecated`. `defined_at` is the file and line of its definition, or `null`. A regular expression looks like any other form here. |
| `spine` | The reading order, as a list of pairs. Each pair has a page and a page that it requires. |
| `links` | The links between pages, as a list of pairs. Each pair has the page with the link and the page that it leads to. |

## wutt init

Sets up a project in the current folder.

```sh
wutt init [--docs DIR] [--agent AGENT] [--command COMMAND]
```

| Option | Effect |
|---|---|
| `--docs DIR` | Use `DIR` as the docs folder. The default is `docs`. |
| `--agent AGENT` | Set up this agent too: `claude`, `codex` or `antigravity` |
| `--command COMMAND` | How the agent runs wutt, relative to the project. By default, this is the wutt that you run now if it is inside the project, and otherwise `wutt`. |

It creates `wutt.yaml` and the glossary folder. It never replaces an existing `wutt.yaml` or an existing skill. With `--agent`, it also writes these files:

| Agent | Hooks | Skill |
|---|---|---|
| `claude` | `.claude/settings.json` | `.claude/skills/wutt/SKILL.md` |
| `codex` | `.codex/hooks.json` | `.agents/skills/wutt/SKILL.md` |
| `antigravity` | `.agents/hooks.json` | `.agents/skills/wutt/SKILL.md` |

If wutt's hooks are there already, it updates only those that an older version of wutt wrote, and leaves the rest of the file alone. For Claude Code, it also allows the agent to load the skill.

## wutt skill

### wutt skill show

Prints the skill for this project.

```sh
wutt skill show [--command COMMAND]
```

### wutt skill install

Writes the skill to `DIR/wutt/SKILL.md`, and replaces the file if it exists.

```sh
wutt skill install [--dir DIR] [--command COMMAND]
```

Without `--dir`, it updates each copy in `.claude/skills` and `.agents/skills`. If there is none, it writes one to `.claude/skills`. `--command` works as in [`wutt init`](#wutt-init).

### wutt skill context

Prints the part of the skill that describes this project. It has the number of errors and warnings, the rules that report errors, and every term with the names to avoid. The skill runs this command each time it loads.

```sh
wutt skill context [--skill-version VERSION]
```

With `--skill-version`, it also says if another version of wutt wrote the skill. The exit code is always 0, because an agent can't load a skill if its command fails.

## wutt hook

Answers an agent's hook. You don't run this command yourself: `wutt init` writes it into the settings of the agent.

```sh
wutt hook AGENT --event EVENT [--no-review]
```

| Argument | Meaning |
|---|---|
| `AGENT` | `claude`, `codex` or `antigravity` |
| `--event` | `post-edit` or `stop`. Codex and Antigravity also use `pre-shell`. |
| `--no-review` | With `stop`, don't ask the agent to look for new terms |

[Working with agents](../working-with-agents.md#the-hooks) explains what each event does.

The command reads the input of the hook as JSON on standard input. How it answers depends on the agent:

| Agent | How wutt lets the agent go on | How wutt sends a report to the agent |
|---|---|---|
| `claude` | Exit code 0 | Exit code 2, with the report on standard error |
| `codex` | Exit code 0 | At `stop`, as for `claude`. After an edit, exit code 0, with the report as `additionalContext` in JSON on standard output. With exit code 2, Codex would show the report instead of the result of the edit. |
| `antigravity` | Exit code 0, with JSON on standard output | Exit code 0, with JSON on standard output. After an edit, this is the result of the edit with the report after it. At `stop`, it is the decision to go on, with the reason. |

For Claude Code and Codex, a message for you goes to standard output, as `systemMessage` in JSON. Without a `wutt.yaml` in the folder of the edited file, or above it, the command always lets the agent go on. At `stop`, the folder in which you started the agent counts instead. If wutt itself fails, it [tells the agent or you](../hooks-and-skill.md#when-there-is-no-full-check).
