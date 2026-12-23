# Working on wutt

## Setup

```sh
python3 -m venv .venv                      # Python 3.11 or later
.venv/bin/pip install -e '.[dev]'
.venv/bin/python tools/check.py            # everything CI checks, in about 10 seconds
```

`tools/check.py` runs ruff, pyright, wutt on its own docs, and the tests in parallel, and prints only what failed. While working, run the part you need, such as `.venv/bin/python -m pytest tests/test_hooks.py`.

## Where things are

| Path | What it holds |
|---|---|
| `wutt/facts.py` | The model of the docs that rules read: mentions, reading order, and why a reader knows a term |
| `wutt/rules/<category>/` | One module per rule, with its documentation and examples in the docstring |
| `wutt/engine.py` | Runs the rules, applies ignore markers and fixes |
| `wutt/parse/` | Markdown and HTML to blocks of text with exact source positions |
| `wutt/files.py` | Every read and write of a user's file, and the cache |
| `wutt/hooks.py`, `wutt/skill.py`, `wutt/skill.md` | What Claude Code runs and reads |
| `docs/` | The user docs, checked by wutt itself |
| `docs/adr/` | Why wutt works this way. Read the matching record before changing a behaviour. |
| `tests/scenarios/` | Small doc sets with the exact diagnostics expected; its README describes the format |

## Making a change

**A bug.** Write the failing test first. If it concerns what wutt reports, make it a scenario. If it concerns commands, hooks or files, use `tests/test_cli.py`, `tests/test_hooks.py` or `tests/test_files.py`. That is where bugs have hidden before, so also try the odd cases: a missing folder, a path outside the docs, a CRLF file, a second run.

**A rule.** One module, documented in its docstring, with at least one failing and one passing example. A new rule starts with `status="preview"`. [Writing rules](docs/writing-rules.md) explains the parts. Then regenerate the reference:

```sh
.venv/bin/wutt rule --all --format md > docs/reference/rules.md
```

**A message.** The wording is part of the interface, because agents act on it. Snapshots pin it. After a deliberate change, run `.venv/bin/python -m pytest --snapshot-update` and read the diff.

**A decision.** A choice that someone could reasonably have made differently gets a record in `docs/adr/`.

**Anything a user notices** gets a line in `CHANGELOG.md` and an update to the docs.

## Pull requests

`main` changes only through a pull request. The "CI passed" check has to be green and the maintainer has to approve. CI runs `tools/check.py` on Linux with every supported Python, and on macOS and Windows with one, and tests the built package. The pull request is then squashed into one commit, with its title and description as the commit message, so write them for someone who reads the history later.

## Rules of the house

- Rules read facts. They never read files, parse Markdown or look at their own level.
- Read and write users' files only through `wutt/files.py`, which keeps line endings.
- Never load anything from `.wutt/cache` that can run code. The folder may come with a cloned repo.
- Never delete or replace a file or folder that wutt didn't write.
- A check that looked at nothing must not look like a check that passed.
- Import slow libraries (`inflect`, `wordfreq`, `networkx`) inside the function that needs them. The hook pays for every import.
- Write docs and messages in plain, complete sentences. Explain a term where the reader first needs it.
