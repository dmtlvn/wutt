# Commands

Every command looks for `wutt.yaml` in the current folder and its parents, or takes `--config PATH`. Paths in the output are relative to the folder that holds `wutt.yaml`. `wutt --version` prints the version.

| Command | What it does |
|---|---|
| [`wutt check`](#wutt-check) | Lint the docs |
| [`wutt rule`](#wutt-rule) | Show or test rules |
| [`wutt config`](#wutt-config) | Show the effective settings, or the JSON Schemas |
| [`wutt scope`](#wutt-scope) | What a reader knows at a point in a page |
| [`wutt ignores`](#wutt-ignores) | List every [ignore marker](term:ignore_marker) |
| [`wutt spine`](#wutt-spine) | Show the [reading order](term:spine) |
| [`wutt term`](#wutt-term) | Show, add, rename or deprecate terms |
| [`wutt plugin`](#wutt-plugin) | Register the plugins that wutt may run |
| [`wutt render`](#wutt-render) | Write the docs as standard Markdown or HTML |
| [`wutt export`](#wutt-export) | Export the terms and links as JSON |
| [`wutt init`](#wutt-init) | Set up a project |
| [`wutt skill`](#wutt-skill) | Show or install the agent skill |
| [`wutt hook`](#wutt-hook) | What the hooks of Claude Code, Codex and Antigravity run |

## wutt check

```sh
wutt check [PATHS...] [--fix] [--unsafe-fixes] [--diff] [--select RULES] [--extend-select RULES]
           [--ignore RULES] [--output-format text|agent|json|github] [--statistics] [--exit-zero]
```

Checks the whole doc set. Some rules need every page, so wutt always reads everything. `PATHS` limits what is reported and what is fixed. A path that doesn't exist is an error. A path without any page or [term entry](term:term_entry), such as an image or a page that `exclude` in `wutt.yaml` leaves out, is named on standard error and skipped. If that leaves nothing to check, wutt stops with exit code 2.

| Option | Effect |
|---|---|
| `--fix` | Apply every [safe fix](term:safe_fix), then report what is left. One fix can make another possible, so wutt repeats until none are left, up to 10 rounds. wutt leaves a file alone if it is outside the project, behind a [symlink](configuration.md#symlinks). |
| `--unsafe-fixes` | With `--fix` or `--diff`, include each [unsafe fix](term:unsafe_fix) too |
| `--diff` | Print the first round of fixes as a diff instead of applying them; exits with 1 if there are any |
| `--select`, `--extend-select`, `--ignore` | Run only these rules, run these too, or don't run these. Each takes codes, names or categories, comma-separated or repeated. |
| `--output-format`, `-f` | `text` (the default), `agent`, `json` or `github` |
| `--statistics` | Count the diagnostics and the ignored diagnostics per [rule](term:rule), instead of listing them |
| `--exit-zero` | Exit with 0 even if there are errors |

The formats:

- **`text`** lists every [diagnostic](term:diagnostic), grouped by file, with its ways out, and ends with a count of the problems, pages and terms.
- **`agent`** lists errors first, then warnings, each with its ways out, at most 20.
- **`json`** is an object with the `version` of this format, now 1, the number of `pages` and `terms` that wutt read, and the `diagnostics`. Each of these has `code`, `name`, `level`, `file`, `line`, `col`, `term`, `message`, `details`, `ways_out`, `fix` and `fingerprint`. If there is a fix, it has a `class`, `safe` or `unsafe`, and `edits`. Each edit replaces the text from `line` and `col` up to, but not including, `end_line` and `end_col` with `replacement`.
- **`github`** prints workflow commands that GitHub shows as annotations.

A message often repeats a part of your docs, such as a link target or a term's summary. In every format but `json`, line breaks and invisible characters in that part show as escapes such as `\n`, and a very long part is shortened in the middle.

Lines and columns count from 1. A column counts characters, not bytes, and a byte-order mark at the start of a file doesn't count. The version goes up when something in the JSON is removed or changes its meaning, not when something is added.

The exit code is 0 when there are no errors, 1 when there are, and 2 when wutt couldn't run, for example because the docs folder doesn't exist, a rule of your own failed, or a plugin isn't [registered](#wutt-plugin).

## wutt rule

```sh
wutt rule CODE-OR-NAME            # one rule's documentation, level and options here
wutt rule --all [--format md]     # the catalogue; md writes the rules reference page
wutt rule [CODE-OR-NAME] --test   # run the examples of one rule, or of every rule
```

## wutt config

```sh
wutt config show [PAGE]           # every rule's level and options, and where each comes from
wutt config schema [--glossary]   # JSON Schema for wutt.yaml, or for term entries
```

With a page, `show` applies the per-file settings for that page. An editor that knows JSON Schema can check and complete the files with the output of `schema`. It covers every rule with its options, including the project's own rules.

## wutt scope

```sh
wutt scope PAGE[:LINE]
```

Lists the terms a reader knows at that line, each with the [justification](term:justification) wutt found, and the terms not known yet, with where each is defined. Without a line, it describes the end of the page.

## wutt ignores

```sh
wutt ignores [PATHS...]
```

Lists every ignore marker, with what it ignores, its comment, and the text it covers. It is meant for a review pass. `PATHS` works as in [`wutt check`](#wutt-check).

## wutt spine

```sh
wutt spine [--format list|mermaid|json]
```

Prints one order in which the pages can be read, a Mermaid diagram of the reading order, or the graph as JSON.

## wutt term

```sh
wutt term list [--undetected]
wutt term show ID-OR-FORM
wutt term new ID --name TEXT --summary TEXT [--form TEXT]... [--reject TEXT]...
wutt term rename OLD NEW
wutt term deprecate ID [--by NEW]
```

`list` prints every term. With `--undetected`, it prints only the terms that wutt doesn't look for in plain text, with the reason and the number of uses without a link. `show` finds a term by its ID, a form or a [rejected form](term:rejected_form), and prints its entry, its [definition site](term:definition_site), and how often each page mentions and highlights it. `new` validates and writes a term entry. `rename` changes a [term ID](term:term_id) in the [glossary](term:glossary) and in every `def:`, `term:` and `fwd:` link. If it can't update a link, because the ID is written with a backslash for example, it names the line and exits with 1. `deprecate` sets the entry's `deprecated` field.

## wutt plugin

```sh
wutt plugin add PATH [--yes]      # register a plugin on this computer
wutt plugin list                  # every registered plugin, and whether it has changed since
wutt plugin remove PATH           # stop running it
```

wutt runs a [plugin](term:plugin) file only after you have [registered](../writing-rules.md#registering-a-plugin) it. `PATH` is a Python file, or a folder with an `__init__.py`. `add` shows the files, or what has changed in them since the last time, and asks. `--yes` answers for you, for example in CI. Without an answer, it registers nothing and exits with 1.

The copies that wutt runs are in `plugins`, in wutt's own folder: `~/Library/Application Support/wutt` on macOS, `~/.config/wutt` on Linux and `%APPDATA%\wutt` on Windows. `remove` deletes every version that came from `PATH`, and leaves your own file alone.

## wutt render

```sh
wutt render [--out DIR]
```

Copies the docs folder to `DIR`, by default `build/docs`, without the glossary, and rewrites the term markup. Each run replaces `DIR`, but only if wutt wrote it: wutt refuses a folder that already holds something else, and any folder that contains or overlaps the docs. It also stops if a [symlink](configuration.md#symlinks) in the docs leads out of the project.

This command is unstable: any release may change what it writes.

| Source | Output |
|---|---|
| `def:` link | `<dfn id="term-ID" title="summary">text</dfn>` |
| `term:` and `fwd:` links | A link to the definition, with the summary as its title; with `term-style: highlight`, a `<span class="term">` instead |
| A link to an unknown ID | The plain link text |

It also writes a `glossary.md`, or `glossary.html` for docs written in HTML only, with every term, its summary and where it is defined. If the docs already have a file with that name, the generated page is `_glossary.md` or `_glossary.html`.

A MkDocs site doesn't need this command: there, wutt [does the same during the build](../publishing.md).

## wutt export

```sh
wutt export json [--out FILE]     # terms, the reading order and the links between pages
```

The `version` in the output works like the one in the JSON of `wutt check`.

## wutt init

```sh
wutt init [--docs DIR] [--agent claude|codex|antigravity] [--command CMD]
```

Creates `wutt.yaml` and the glossary folder, leaving existing files alone. With `--agent claude`, it also adds the wutt hooks to `.claude/settings.json`, or updates those an older version wrote, allows the agent to load the skill, and installs the skill unless `.claude/skills/wutt/SKILL.md` exists. With `--agent codex` or `--agent antigravity`, it adds the hooks to `.codex/hooks.json` or `.agents/hooks.json`, and installs the skill in `.agents/skills`. `--command` says how the agent runs wutt, relative to the project; by default that is the wutt running now if it is installed inside the project, and `wutt` otherwise.

## wutt skill

```sh
wutt skill show [--command CMD]      # the skill for this project
wutt skill install [--dir DIR] [--command CMD]
                                     # write it to DIR/wutt/SKILL.md
wutt skill context [--skill-version VERSION]
```

`install` replaces an existing file. Without `--dir`, it updates each copy in `.claude/skills` and `.agents/skills`, and writes a first one to `.claude/skills`. `context` prints the part of the skill that describes this project: the errors and warnings now, the mandatory rules, and every term with the names to avoid. The skill runs it each time it loads. It always exits with 0, because a failing command would stop the skill from loading at all; with `--skill-version`, it also says when the skill was written by another version of wutt.

## wutt hook

```sh
wutt hook claude --event post-edit|stop [--no-review]
wutt hook codex --event pre-shell|post-edit|stop [--no-review]
wutt hook antigravity --event pre-shell|post-edit|stop [--no-review]
```

Reads the hook input of an agent as JSON on standard input. For Claude Code and Codex, it answers with exit code 0 to let the step proceed, or 2 to send the report on standard error back to the agent. A message for the user goes to standard output, as `systemMessage` in JSON. After an edit in Codex, the exit code is always 0 and the report goes to standard output as `additionalContext`, because Codex would otherwise show the report instead of the result of the edit. For Antigravity, the exit code is always 0, and the answer is JSON on standard output: the result of the edit with the report after it, or the decision to go on with its reason. In a folder without `wutt.yaml`, it always lets the step proceed. `--no-review` leaves out the question about new names that `stop` asks an agent that wrote new text. [Working with agents](../working-with-agents.md) explains what each event does.
