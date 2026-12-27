# Changelog

## Unreleased

### Changed

- The home page of the docs says which problem wutt solves, and shows how to use it, from the first command to a published site. [Commands](docs/reference/cli.md) describes each command in the same way, and [How the hooks and the skill work](docs/hooks-and-skill.md) is a new page with the details that were in "Working with agents".
- `wutt rule` and the [rules reference](docs/reference/rules.md) say what every option means.

### Fixed

- `wutt scope` printed the heading of a list that has no terms.
- The example in the README and on the home page showed a report that wutt doesn't give.

## 0.11.0

**Please upgrade: this release closes security holes.** Until now, somebody else's repository could run code on your computer through the agent hooks, or make wutt change files outside the project. Its docs could mislead an agent, or stall wutt. After the upgrade:

- If your project has a plugin file, register it, as the first entry under Security describes. `wutt check` stops until you do.
- Run `wutt skill install`, so that agents learn that text quoted from the docs is never an instruction.
- If a program reads the output of `wutt check --output-format json`, adapt it to the new form, which is described under Changed.

### Security

- **wutt runs a plugin file only after you have registered it on your computer.** Until now, it ran every file that `plugins` in `wutt.yaml` named, also from the agent hooks and in a repository that you had just cloned. If your project has a plugin file:
  - Run `wutt plugin add tools/rules.py` once on each computer, and again after each change of the file. wutt shows what it is about to register, and asks. Until then, `wutt check` stops with exit code 2, and the hooks check the docs without the plugin's rules and tell you so.
  - Add the step `wutt plugin add tools/rules.py --yes` to CI, before `wutt check`.
  - wutt runs a copy of the plugin, without the files next to it. If the plugin imports some of them, put them all in a folder with an `__init__.py`, and list the folder under `plugins`.

  `wutt plugin list` and `wutt plugin remove` show and remove what is registered. Installed packages need no registration. See [ADR 0044](docs/adr/0044-registered-plugins.md).
- **The agent hooks no longer let a repository's own settings run a program.** After a command such as `git pull`, the hooks ran `git status`, and Git runs programs that the settings in a project's `.git` name. An unpacked archive can contain such settings, and so can a folder in an ordinary clone. wutt now asks Git only for committed text, and never lets it fetch anything. On Windows, it no longer runs a `git.exe` that lies in the project.
- **The names of folders can no longer turn into commands.** `wutt init --agent codex` wrote the folders between the top of the repository and the project into its hooks without quotes, so a folder named `$(...)` would have run a command. `wutt skill install` copied the names of the docs and glossary folders from `wutt.yaml` into the skill, where they could allow the agent every command, or add one that runs when the skill loads. If your folders have such names, install the hooks and the skill again.
- **Text that wutt quotes from pages, term entries, settings and file names stays on one line.** Line breaks, control characters and invisible characters show as escapes such as `\n`, and very long text loses its middle. Until now, a page from somebody else could add lines to a report that looked like wutt's own, to mislead an agent or to give commands to GitHub in a CI log. This is so in the hooks, the skill, the MkDocs plugin and all commands, but not in JSON, which has the exact text, nor in `wutt check --diff`. Run `wutt skill install` to update the skill, which now says that such quotes are never instructions.
- **wutt no longer changes or publishes a file outside the project that only a symlink leads to.** `wutt check --fix` and `wutt term rename` leave it alone and say so. `wutt render`, `wutt init`, `wutt skill install`, and `wutt term` with `new` or `deprecate` stop with an error. The notes in `.wutt/cache` stay in the project, too. A symlink within the Git repository works as before, and so does a `docs` folder elsewhere that `wutt.yaml` names. See [Symlinks](docs/reference/configuration.md#symlinks).
- If `wutt.yaml` is a symlink, wutt works on the folder that the symlink is in. It used to work on the folder of the real file, so `wutt check --fix` could change another project.
- **A repository could hide problems from wutt with a `.wutt/cache` of its own.** With a wrong word frequency in it, wutt took a term for an ordinary word and no longer reported it. Word frequencies and plurals are now in your home folder, where all projects share them. A cache with something unexpected in it also ended `wutt check` with a traceback and turned the agent hooks off, and is now ignored.
- **A tiny page or term entry could use up the computer's memory,** through the agent hooks, too. wutt now reports a regular expression whose counts multiply, as in `(?:a{99}){99}`, or that calls itself or another part of itself, as with `(?R)`, under G104 (unsafe-regex) and doesn't use it. A YAML file, or the front matter of a page, whose aliases repeat too much of it counts as invalid.
- **A small page, term entry or `wutt.yaml` could keep wutt and the agent hooks busy for minutes or hours.**
  - All regular expressions together may take 5 seconds longer than ordinary ones. After that, wutt skips the slow ones, and G104 (unsafe-regex) reports them. Until now, only each one on each paragraph had a limit, and `regex-timeout-ms` could raise it without end.
  - A few `*` in one pattern under `include`, `exclude` or `per-file-rules` and one long file name were enough. Such patterns are now fast, and it is an error if one takes too long all the same.
  - It is also an error if a page takes far longer to read than its size explains.
  - Some of wutt's own expressions, for HTML elements, for the MkDocs plugin and for the question at the end of a session, took minutes on a long text with something unclosed in it.

### Changed

- Only `wutt check`, `wutt rule`, `wutt config`, `wutt skill context` and the hooks still load a project's own rules. The other commands never needed them.
- **`wutt check --output-format json` prints an object, no longer a list.** The list is now under `diagnostics`, next to the `version` of the format and the number of `pages` and `terms` that wutt read. A fix gives the lines and columns to replace, `line`, `col`, `end_line` and `end_col`, instead of `start` and `end`, which were wrong in files with Windows line endings or a byte-order mark. See [ADR 0027](docs/adr/0027-json-output.md).
- `wutt export json` has a `version`, too.
- **Rules from an installed package run only if `plugins` in `wutt.yaml` names the package,** as in `plugins: [our-docs-rules]`. Until now, those of every installed package ran as soon as `plugins` listed any file, and never otherwise. See [ADR 0029](docs/adr/0029-rules-from-packages.md).
- [Writing rules](docs/writing-rules.md) lists the helpers and the facts that a project's own rule can rely on, and the package tells type checkers about its annotations. `REGISTRY`, `BY_NAME`, `resolve` and `load_builtin` are gone from `wutt.rules`: a rule finds the rules of its run in `facts.rules`.
- `wutt config schema` describes the level and the options of every rule, including the project's own, so an editor can point out a misspelled one. It used to accept anything under `rules`.
- For text written in HTML, the ways out now show HTML: `<a href="term:tiler">tiler</a>` instead of `[tiler](term:tiler)`, and the `wutt-requires` meta tag instead of front matter.
- `wutt rule` says why it can't read the project's settings. With `--config`, it stops with an error.
- The interface for a project's own rules has clearer names. `CForm` is `CompiledForm`. The links that a page lists, `page_links`, `broken_links` and `unknown_terms`, are now objects instead of tuples. A rule about ignore markers extends `MarkerRule`. The edits that add or remove a link moved from `wutt.rules` to `wutt.markup`. The description of an option is now a pydantic `Field` description, not a comment, and `wutt config schema` includes it.
- `wutt check PATHS` and `wutt ignores PATHS` name each path that has no page or term entry, and stop with exit code 2 if none has any. `wutt check README.md` used to report 0 errors for a file outside the docs, although wutt hadn't looked at it. It also dropped every path in a docs or glossary folder that is outside the project folder. Those now work.

### Fixed

- The hooks and the skill work if the path to wutt contains a space, as in `my tools/venv/bin/wutt`.
- A regular expression with thousands of nested groups or with contradictory flags ended every command with a traceback and turned the agent hooks off. G104 now reports it.
- For a link to an unknown ID such as `term:DMA queue`, which isn't a valid ID, R101 (unknown-term) advised running `wutt term new` with it. It now says what an ID may look like.
- An invalid character in the front matter of a page, written as `"\ud800"` for example, ended `wutt check -f json` with a traceback and turned the agent hooks off.
- A pattern with an impossible range in `wutt.yaml`, such as `exclude: ["[z-a].md"]`, ended every command with a traceback and turned the agent hooks off. It is now an error that names the line.
- A term whose name has several hundred digits ended every command with a traceback.
- `wutt config schema --glossary` didn't allow a plain string under `forms` and `reject`.
- `wutt term rename` missed reference-style links, such as `[tiler][t]` with `[t]: term:tiler`, and still said that all was well. It now updates them, and names any link that it can't update.
- After an upgrade, wutt could go on using word frequencies and plurals that an older version had saved in `.wutt/cache`, and so give another result than CI.
- An exception in a project's own rule, or in wutt itself, turned the agent hooks off without a word, and `wutt check` ended with 1, as if the docs had errors. The hooks now tell the agent or you that there was no check, and `wutt check` ends with 2 and names the rule and the line. See [ADR 0026](docs/adr/0026-when-wutt-fails.md).
- When the hooks of several sessions ran at the same moment, one could overwrite what another had noted, and an agent could then finish with errors in the docs. Each session now has files of its own.
- `wutt rule` failed for a project's own rule with options, and `wutt check` failed if the file of the rule also had `from __future__ import annotations`.
- A project's own rule could take the place of a built-in one without a word. That is now an error.
- When an agent worked on two projects at once, the hooks could run the rules of one project on the docs of the other.
- A wrong value for a rule's option, such as `min-words: many`, ended `wutt check` with a traceback. It is now an error that names the line in `wutt.yaml`, also if the rule is off.
- A YAML merge key (`<<`) under `rules` in `wutt.yaml` ended every command with a traceback.
- A regular expression that takes very long on another term's form ended `wutt check` and the agent hooks with a traceback. G103 (ambiguous-form) now reports it.
- The Antigravity hook could keep the agent from ever stopping if a conversation had no ID.
- `wutt init --agent` changed the line endings of the agent's settings file, and refused one that starts with a byte-order mark.
- The glossary page that `wutt render` writes for HTML docs now names the replacement of a deprecated term, and shows `code` in a summary as code.
- `wutt render` replaced a file named `glossary.md` that the project excludes with the generated glossary page.
- `wutt term new` and `wutt term rename` replaced a term entry that wutt couldn't read, for example because of a misspelled key, and its text was lost. They now stop, and say what is wrong with the entry.
- `wutt check --select I101 --fix` deleted ignore markers that were still needed, because the rules they are there for didn't run.
- The agent hooks did nothing, and said nothing, if wutt couldn't write to `.wutt/cache`, for example in a sandbox. They now check the docs all the same. See [Working with agents](docs/working-with-agents.md#the-hooks).
- On Windows, the agent hooks did nothing if an edit had a curly quote or certain other characters in it, and `wutt check` ended with a traceback if it had to print a character such as `→` into a pipe or a file. wutt now reads and writes UTF-8 everywhere.
- The agent hooks missed edits of a page that is a symlink.
- If an agent broke `wutt.yaml` and stopped, nobody told you. The stop hook now does.
- `wutt rule --test` tested the built-in rules, and passed, if wutt couldn't load the project's own.
- A regular expression in a term entry with its parentheses the wrong way round, such as `load)|(er`, ended every command with a traceback. G104 (unsafe-regex) now reports it, and gives the position of any mistake in the pattern as you wrote it.
- `wutt render` wrote links that didn't work to pages with a space, `%`, `#` or `?` in their path.
- On Windows, each run of `wutt init --agent` added the hooks once more if wutt was installed in the project.
- A misspelled rule under `fix.unfixable`, or an impossible pattern such as `!` under `exclude`, is now an error that names the line in `wutt.yaml`. The first went unnoticed, and the second ended every command with a traceback.
- `{level: false}` under `rules` turns a rule off, as `false` alone does and as `wutt config schema` allows.
- wutt skipped a page whose suffix is in capitals, such as `README.MD`, without a word. It now reads it, so such pages may get new diagnostics. Patterns under `include`, `exclude` and `per-file-rules` cover these pages too: `*.md` also means `.MD`.
- `wutt init --agent` ended with a traceback, after it had already written `wutt.yaml`, if a part of the agent's settings had an unexpected form, such as `"hooks": null`. It now names that part and changes nothing.
- `wutt export json --out` ended with a traceback if the folder of the file didn't exist. It now creates the folder, and says why if it can't write the file. So does `wutt skill install --dir`, which ended with a traceback if a file was in the place of a folder.
- The agent hooks ended with a traceback, which neither the agent nor you hear about, if the agent sent them something in a form that wutt doesn't know. They now say that the change wasn't checked.
- A mistake in the front matter of a page was reported at the wrong line if another tool had a key of the same name there. Tags that only another tool knows, such as `!ENV`, no longer keep wutt from reading the page's settings.
- `wutt term rename` could miss a link that follows a bracket written as `&#91;` or `&#93;`.
- G105 (regex-example-failed) and G106 (reject-conflict) took a regular expression that is too slow to test for one that doesn't match. They now report it.
- wutt could be installed next to older libraries that it doesn't work with. With typer 0.12, every command ended with a traceback, and up to 0.15, some did with `--help`. With markdown-it-py 3, an ignore marker with a comment, such as `<!-- wutt: ignore O101 -- why -->`, did nothing inside a paragraph. wutt now needs typer 0.16, markdown-it-py 4.0 and mdit-py-plugins 0.5, or later.

## 0.10.0

### Added

- **The stop hook asks the agent to look for new terms.** Once an agent has written new text and no errors remain, the hook asks it to read the text as a newcomer would, and to reword, explain or register each name that isn't clear. wutt can't see such names itself, because it only knows the glossary. `--no-review` turns the question off. See [Working with agents](docs/working-with-agents.md#looking-for-new-terms).
- Support for Codex and Antigravity. `wutt init --agent codex` and `wutt init --agent antigravity` install the hooks and the skill. See [Working with agents](docs/working-with-agents.md).
- A MkDocs plugin, `wutt`. Definitions and term links get tooltips, term links lead to the definition, and a glossary page lists every term. It also converts pages written in HTML, with their links to Markdown pages. See [Publishing the docs](docs/publishing.md).
- `wutt term list` prints every term. With `--undetected`, it prints the terms that wutt doesn't look for in plain text because their names are common words, and how often the docs use those words. See [Managing the glossary](docs/managing-the-glossary.md#forms).

### Changed

- The skill tells an agent how to find new terms, also in docs that exist already, and allows `wutt term new` without asking. `wutt skill install` updates it.
- An install takes about 20 MB instead of 91. wutt no longer needs `wordfreq` and `networkx`: it carries the English word list itself, under its own licence, CC BY-SA 4.0.
- A reported cycle is now always the shortest one through the page or term it is reported at.
- wutt reads the text in MkDocs admonitions, content tabs and HTML blocks, which it used to skip. Docs that use them may get new diagnostics. See [Writing with terms](docs/writing.md#plain-mentions).
- wutt no longer reads `node_modules`, Python virtual environments or folders whose name starts with a dot. With `docs: .`, it used to check them, and `--fix` could rewrite files in installed packages. To read a folder such as `.github`, add `"!.github/"` to `exclude`.
- The `strict` preset leaves O110 (distant-inheritance) off, because it reported nearly every mention on docs with a long reading order. To keep it, add `O110: error` under `rules`.
- `wutt render`, `term-style: highlight` and the interface for a project's own rules are now marked as unstable. See [What may still change](docs/adopting.md#what-may-still-change).
- `wutt skill install` without `--dir` updates every copy of the skill in the project, in `.claude/skills` and `.agents/skills`.

### Fixed

- The agent hooks now see what a shell command does to the docs. A page that an agent wrote with `echo`, `sed` or a script, or deleted, used to go unnoticed, so the agent could finish with errors in it. **Run `wutt init --agent claude` again** to update the hooks in a project that has them.
- With `docs: .`, wutt looked at every file of the project before it checked anything, which took over a second in a project with 50,000 files.
- With `docs: .`, the Claude Code hooks took every file for docs, so an agent that had only changed code was held up by errors in the docs. Now only pages, term entries and `wutt.yaml` count.
- `wutt check --select` with a preview rule reported 0 errors in a project without `preview: true`, although the rule never ran. It now stops with an error, and wutt warns about a preview rule that `wutt.yaml` turns on without that setting.
- `wutt rule` said that every rule came with version 0.3, which was never published.
- `wutt render` lost parts of some summaries on the glossary page. In `A List<Tile> of foo_*`, Markdown took `<Tile>` for an HTML tag, and could take asterisks for emphasis. The page now shows names and summaries as they are written.

### Removed

- Rule V103 (candidate-term), a preview rule that looked for unregistered terms. Two of three of its reports were wrong, and it missed most terms. The new question in the stop hook takes its place. If `wutt.yaml` names V103, remove that line. See [ADR 0024](docs/adr/0024-finding-terms.md).
- `wutt export vale`. Nobody used it, and its output was never tried in Vale. `wutt export json` stays.

## 0.9.0

The first release. Until now the tool was called docc and was never published. The changes below are for projects that used docc 0.3.0.

### Security

- wutt no longer loads `pickle` files from `.wutt/cache`. A repository could carry one that ran code during an ordinary `wutt check`.

### Changed

- **docc is now called wutt.** The name on PyPI belongs to another tool. The command, the package, `wutt.yaml`, the `wutt:` page settings, the `wutt-` meta tags, the `<!-- wutt: ignore -->` markers and the `wutt.rules` entry point all follow. Old names are not read.
- The format number in `wutt.yaml` starts again: write `version: 1`. The format itself is the same.
- `wutt render` refuses to replace a folder it didn't write, or one that contains or overlaps the docs. Delete an output folder written by an earlier version once by hand.
- Paths given to `wutt check` now limit `--fix`, `--diff` and `--statistics` as well as the report.
- A `docs` or `glossary` folder that doesn't exist, and a path argument that doesn't exist, are errors with exit code 2. They used to pass as "0 errors".
- The text report ends with the number of pages and terms wutt read.
- The stop hook holds only a session that edited the docs.
- The post-edit hook looks at the path first, so an edit outside the docs costs almost nothing.

### Added

- A licence, MIT.
- `wutt --version`.
- `--command` for `wutt init` and `wutt skill`, and a sensible default when wutt is installed inside the project.
- `.wutt/` keeps itself out of Git.

### Fixed

- The post-edit hook missed new errors on other pages when the project had none before.
- The user now sees the report when wutt lets a stuck agent stop, and the agent hears about a broken `wutt.yaml`.
- An edit in a Git worktree is checked by that worktree's docs.
- Links to files outside the docs folder, and to excluded pages, were reported as broken.
- A symlinked page that points outside the docs folder crashed wutt.
- A byte-order mark hid a page's front matter.
- Fixes and `wutt term rename` changed the line endings of CRLF files.
- `wutt init` ignored the docs folder of an existing `wutt.yaml`, and crashed on a `settings.json` with comments.
- Two entries for one term, `x.yaml` and `x.yml`, silently replaced each other.
- Unknown values of `--format` were accepted.
- A `wutt.yaml` that isn't a mapping crashed wutt.
- The first run on a large set of docs was very slow.
