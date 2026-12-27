# Working on wutt

## Setup

```sh
python3 -m venv .venv                      # Python 3.11 or later
.venv/bin/pip install -e '.[dev]'
.venv/bin/python tools/check.py            # everything CI checks, in about 10 seconds
```

`tools/check.py` runs ruff, pyright, wutt on its own docs, a build of the docs site, a check of the release notes, and the tests in parallel, and prints only what failed. While working, run the part you need, such as `.venv/bin/python -m pytest tests/test_hooks.py`.

## Where things are

| Path | What it holds |
|---|---|
| `wutt/cli.py` | The commands. What they do is in the modules below. |
| `wutt/facts.py` | The model of the docs that rules read: mentions, reading order, and why a reader knows a term |
| `wutt/rules/<category>/` | One module per rule, with its documentation and examples in the docstring |
| `wutt/project.py` | Finds and reads the settings, rules, term entries and pages of a project |
| `wutt/plugins.py` | Loads a project's own rules, from its files and from packages |
| `wutt/registry.py` | The plugin files that the user has registered, and the copies of them that wutt runs |
| `wutt/engine.py` | Runs the rules, applies ignore markers and fixes |
| `wutt/glossary.py`, `wutt/forms.py`, `wutt/words.py` | Term entries, how their forms are found in a text, and what wutt knows about English words |
| `wutt/parse/` | Markdown and HTML to blocks of text with exact source positions |
| `wutt/markup.py` | How a term link is written in Markdown and in HTML |
| `wutt/render.py`, `wutt/mkdocs.py`, `wutt/glossary_page.py` | Term links for a site: a rendered copy, the MkDocs plugin, and the page that lists every term |
| `wutt/files.py`, `wutt/yaml_files.py` | Every read and write of a user's file, and the cache |
| `wutt/hooks.py`, `wutt/watch.py`, `wutt/review.py` | What the hooks say to an agent |
| `wutt/agents.py` | What differs between agents: the input of their hooks, how they hear an answer, and where their files are |
| `wutt/install.py`, `wutt/skill.py`, `wutt/skill.md` | What `wutt init` writes, and the skill |
| `docs/` | The user docs, checked by wutt itself |
| `mkdocs.yml` | The docs site. `.venv/bin/mkdocs serve` shows it while you write. A new page goes into its `nav`. |
| `docs/adr/` | Why wutt works this way. Read the matching record before changing a behaviour. |
| `tests/scenarios/` | Small doc sets with the exact diagnostics expected; its README describes the format |

## Making a change

**A bug.** Write the failing test first. If it concerns what wutt reports, make it a scenario. If it concerns commands, hooks or files, use `tests/test_cli.py`, `tests/test_hooks.py` or `tests/test_files.py`. That is where bugs have hidden before, so also try the odd cases: a missing folder, a path outside the docs, a CRLF file, a second run.

**A rule.** One module, documented in its docstring, with at least one failing and one passing example. A new rule starts with `status="preview"`. [Writing rules](docs/writing-rules.md) explains the parts. Then regenerate the reference:

```sh
.venv/bin/wutt rule --all --format md > docs/reference/rules.md
```

**A message.** The wording is part of the interface, because agents act on it. Snapshots pin it. After a deliberate change, run `.venv/bin/python -m pytest --snapshot-update` and read the diff.

**A decision.** A choice that is expensive to reverse, or that a new reader would reverse by mistake, gets a record in `docs/adr/`. `.claude/skills/adr/SKILL.md` has the template and the rules. A smaller choice gets a comment in the code that says why.

**Anything a user notices** gets a line under `## Unreleased` at the top of `CHANGELOG.md`, and an update to the docs.

## Tests

| Layer | What it holds |
|---|---|
| Examples in each rule's docstring | The smallest case that fails and the smallest that passes, for every rule |
| Scenarios, in `tests/scenarios/` | Small doc sets with the exact diagnostics expected. One behaviour each, named after it. |
| Properties, with Hypothesis, in `tests/test_property.py` | What holds for any docs: safe fixes don't change the visible text, positions point at the source, Markdown and HTML agree, arbitrary input never crashes wutt |
| The other files in `tests/` | What a user or an agent sees from commands and hooks, and which files change |

A test states what is intended, not what the code does today. That matters all the more because agents write most of the code. So the expected result of a scenario comes from the decision records and the rule's documentation, not from running wutt. wutt's own docs have to pass without a warning, too.

High coverage says little here: most bugs so far were in lines that the tests did run. `.venv/bin/mutmut run` shows which changes to the code no test notices. It takes about half an hour, so it isn't part of the normal checks.

## Pull requests

`main` changes only through a pull request. The "CI passed" check has to be green and the maintainer has to approve. CI runs `tools/check.py` on Linux with every supported Python, and on macOS and Windows with one. It also runs the tests with the lowest versions of the dependencies that `pyproject.toml` allows, and tests the built package. The workflows name each GitHub Action by its commit, with the version in a comment, and Dependabot proposes new ones once a month. The pull request is then squashed into one commit, with its title and description as the commit message, so write them for someone who reads the history later.

## Releases

Only the maintainer releases. wutt isn't on PyPI yet, so a release is a tag on `main` and a page on GitHub with the wheel and the source archive.

1. In a pull request, set the version in `wutt/__init__.py`, rename `## Unreleased` in `CHANGELOG.md` to that version, and refresh the installed skill, which carries the version too:

   ```sh
   .venv/bin/wutt skill install --command .venv/bin/wutt
   ```

2. After the merge, tag `main`:

   ```sh
   git switch main && git pull
   git tag v0.9.0 && git push origin v0.9.0
   ```

The Release workflow then checks that the tag is on `main`, matches the version and has notes in the changelog. It runs all of CI, and publishes the package that CI tested. If it stops before publishing, delete the tag, fix the problem and tag again.

## Rules of the house

- Rules read facts. They never read files, parse Markdown or look at their own level.
- Read and write users' files only through `wutt/files.py`, which keeps line endings.
- Print text from pages, entries, settings and file names only through `one_line` in `wutt/text.py`. A stranger may have written it.
- Never load anything from `.wutt/cache` that can run code. The folder may come with a cloned repo.
- Run Git only through `git` in `wutt/files.py`, and only to read what is committed. A command that looks at the working files, such as `git status`, runs programs that the repository's settings name.
- Never delete or replace a file or folder that wutt didn't write.
- Never write to a path in a project before `leads_out` or `make_sure_it_stays` in `wutt/project.py` has looked at it. A symlink may lead anywhere.
- A check that looked at nothing must not look like a check that passed.
- Nothing in `.wutt/cache` may decide what `wutt check` reports, for the same reason that it may not run code.
- Import `inflect`, which is slow, inside the function that needs it. The hook pays for every import.
- Write docs and messages in plain, complete sentences. Explain a term where the reader first needs it.
- In the docs, follow the spirit of STE-100 (Simplified Technical English): at most 25 words in a sentence, active voice, no idioms, no semicolons in running text, and one name for each concept. Contractions are fine.
