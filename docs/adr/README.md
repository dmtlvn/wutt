# Decision records

These records explain why wutt works the way it does. Each one covers a single decision: the problem, what was decided, which options were rejected, and what the decision costs. Read them before changing how wutt behaves, not to learn how to use it. Some mention the first draft or an earlier draft. These are design documents from the autumn of 2026 that were never published.

| Record | Decision | Status |
|---|---|---|
| [0001](0001-record-decisions.md) | Each design decision gets a short record in this folder | superseded by [0030](0030-which-decisions-get-a-record.md) |
| [0002](0002-remind-dont-gate.md) | wutt reports problems, and by default fails a check only on inconsistent data | accepted |
| [0003](0003-one-file-per-term.md) | Each term is one YAML file, named after its ID | accepted |
| [0004](0004-term-links.md) | Terms are marked with ordinary links that carry IDs | accepted |
| [0005](0005-plain-mentions.md) | Unmarked terms count only where their wording is distinctive | accepted |
| [0006](0006-regular-expressions.md) | Forms may be regular expressions, and wutt tests them and limits their time | accepted |
| [0007](0007-reading-order.md) | Pages declare what to read first, as a graph without cycles | accepted |
| [0008](0008-facts-and-rules.md) | The engine records every reason why a reader may know a term, and rules judge them | accepted |
| [0009](0009-every-question-is-a-rule.md) | Every judgement about the docs is a rule that a project can set | accepted |
| [0010](0010-ignore-markers.md) | Ignore markers need no reason, and wutt lists them all | accepted |
| [0011](0011-fixes.md) | wutt fixes only what has one right answer | accepted |
| [0012](0012-agents.md) | Hooks tell the agent about problems right after an edit, and hold it while errors remain | accepted |
| [0013](0013-rendering.md) | wutt renders a standard copy of the docs for any site generator | accepted |
| [0014](0014-exact-positions.md) | wutt works out source positions itself, on top of two standard parsers | accepted |
| [0015](0015-local-and-fast.md) | wutt uses no network and no language model, so the same docs give the same result | accepted |
| [0017](0017-mkdocs-plugin.md) | The MkDocs plugin changes the finished HTML, not the Markdown | accepted |
| [0018](0018-word-list.md) | wutt carries the English word list instead of the wordfreq library | accepted |
| [0019](0019-skipped-folders.md) | wutt never reads installed packages, and reads hidden folders only on request | accepted |
| [0021](0021-codex.md) | Codex gets the same hooks as Claude Code, through a thin adapter | superseded by [0039](0039-one-adapter-per-agent.md) |
| [0022](0022-containers.md) | wutt reads the text in admonitions, tabs and HTML blocks | accepted |
| [0023](0023-shell-edits.md) | wutt tells what a shell command changed by when files changed | accepted |
| [0024](0024-finding-terms.md) | The agent, not wutt, looks for unregistered terms | accepted |
| [0025](0025-antigravity.md) | In Antigravity, a report is added to the result of the tool | superseded by [0039](0039-one-adapter-per-agent.md) |
| [0026](0026-when-wutt-fails.md) | When wutt fails, it says so and holds nobody | accepted |
| [0027](0027-json-output.md) | The JSON output gives places as lines and columns, not as offsets | accepted |
| [0028](0028-rules-of-a-run.md) | Each run has a set of rules of its own | accepted |
| [0029](0029-rules-from-packages.md) | Rules from a package run only if the settings name it | accepted |
| [0030](0030-which-decisions-get-a-record.md) | Only decisions that are hard to reverse, or easy to reverse by mistake, get a record | accepted |
| [0031](0031-fields-of-an-entry.md) | A term entry has five fields, and only the name and the summary are required | accepted |
| [0032](0032-what-introduces-a-term.md) | A link to a page introduces only the terms that its text names and that it leads to | accepted |
| [0033](0033-docs-of-a-rule.md) | A rule's documentation and tests live in its module | accepted |
| [0034](0034-what-may-change.md) | Only three parts of wutt may change without instructions in the changelog | accepted |
| [0035](0035-terms-in-the-skill.md) | The skill prints the project's terms when it loads, and holds no copy of them | accepted |
| [0036](0036-no-code-from-the-docs.md) | Except for plugins, wutt runs no code that comes with the docs | accepted |
| [0037](0037-no-page-cache.md) | wutt reads and parses every page on every run | accepted |
| [0038](0038-version-of-the-json.md) | The output for programs is an object with a version | accepted |
| [0039](0039-one-adapter-per-agent.md) | Every agent gets the same behaviour, through a small adapter of its own | accepted |
| [0040](0040-messages-are-an-interface.md) | The wording of a rule's message is an interface: it says what to do, and tests pin it | accepted |
| [0041](0041-python.md) | wutt is written in Python | accepted |
| [0042](0042-english-only.md) | wutt understands only English | accepted |
| [0043](0043-new-rules-start-in-preview.md) | A new question about the docs gets a new code and starts in preview | accepted |
| [0044](0044-registered-plugins.md) | wutt runs a plugin file only after the user has registered it on this computer | accepted |

## Numbers no longer used

Two records weren't about wutt's design. Commit `a4b946f` has their text.

- **0016** was about testing. The layers of tests are now in `CONTRIBUTING.md`, and the decision about the wording of messages is [0040](0040-messages-are-an-interface.md).
- **0020** was about the site for wutt's own docs. The reasons are now in `mkdocs.yml` and `.github/workflows/docs.yml`.

## Adding a record

A decision gets a record if it is expensive to reverse, or if a new reader would reverse it by mistake ([0030](0030-which-decisions-get-a-record.md)). The template, the rules for changing a record, and the questions for a review are in [`.claude/skills/adr/SKILL.md`](https://github.com/dmtlvn/wutt/blob/main/.claude/skills/adr/SKILL.md). That file is written for AI agents, and it holds for people, too.
