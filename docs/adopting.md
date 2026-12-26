---
wutt:
  requires: [rules.md]
---
# Adopting wutt

A new project can follow [Getting started](getting-started.md) and stay clean from its first page. This page covers an existing doc set, CI, pre-commit, what may still change, and the limits to keep in mind.

## On an existing doc set

The defaults are made for this. Out of the box, only inconsistent data is an error, and a doc set without any term markup has none, so the first run fails on nothing. Adoption then goes in steps:

1. **Set up.** Run `wutt init`. If some pages are clearly meant to be read in order, add their `requires` lists.
2. **Register the main terms.** Start with the 20 or 30 concepts that a newcomer has to learn, and the names that cause the most confusion. An agent can draft the entries: ask it to load wutt's [skill](term:skill) and look through the docs for unregistered terms. It then goes through the pages in reading order, and also collects the variant spellings it finds, which become rejected forms. A maintainer reviews the entries.
3. **Work through the warnings,** a page or a rule at a time. `wutt check --select O101 docs/hw` narrows the report.
4. **Make rules mandatory** one at a time, by raising them to `error`, the way projects adopt ruff.

There is no baseline file. Warnings don't fail anything, so there is nothing to grandfather.

## In CI

```sh
wutt check --output-format github
```

prints annotations that GitHub shows on the changed lines. The exit code is 0 when there are no errors, 1 when there are, and 2 when wutt couldn't run, for example because `wutt.yaml` is invalid or names a folder that doesn't exist. The last line says how many pages and terms wutt read, so a check that looked in the wrong place is easy to spot. Warnings never fail the job.

A GitHub Actions job looks like this:

```yaml
name: docs
on: [pull_request]
jobs:
  wutt:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v7
      - uses: actions/setup-python@v7
        with:
          python-version: "3.12"
      - run: pip install git+https://github.com/dmtlvn/wutt.git   # not on PyPI yet
      - run: wutt check --output-format github
```

If the project has a [plugin](writing-rules.md#registering-a-plugin) with rules of its own, the job has to register it before the check, in the version that it checks out:

```yaml
      - run: wutt plugin add tools/wutt_local.py --yes
```

## With pre-commit

The order rules need the whole doc set, so the hook checks everything rather than the changed files:

```yaml
# .pre-commit-config.yaml
repos:
  - repo: local
    hooks:
      - id: wutt
        name: wutt
        entry: wutt check
        language: system
        pass_filenames: false
        files: ^(docs/|wutt\.yaml)
```

## What may still change

wutt hasn't reached version 1.0. Three parts of it are unstable, which means that any release may change them:

- `wutt render`, which writes a standard copy of the docs;
- the setting `term-style: highlight`;
- the Python interface for a project's own rules.

If you rely on one of them, install a fixed version of wutt and read the changelog before you upgrade. Your docs themselves depend on the other parts: `wutt.yaml`, the term entries, the links and the ignore markers. Those may change before 1.0 too, but the changelog will then say what to do.

## What wutt can't do

wutt is deliberately narrow. Knowing its limits helps decide what review still has to cover.

- **It doesn't read every Markdown dialect.** It knows MkDocs admonitions, content tabs and HTML blocks, but not what other extensions, macros or included files add. [Writing with terms](writing.md#plain-mentions) has the list.
- **It only knows registered terms.** A new concept that nobody added to the [glossary](term:glossary) is invisible to `wutt check`, and so to CI, however badly the page explains it. An agent with wutt's [hooks](term:hook) is asked to [look for such names](working-with-agents.md#looking-for-new-terms) in its own text. In pages that people write, only a reader finds them.
- **It understands only English.** In other languages, it misses many forms of a word, and takes everyday words for terms.
- **It misses everyday words.** A form that is a common English word counts only where a link marks it, unless a maintainer says otherwise. "4 channels" on a page about memory goes unnoticed if "channel" also means a tensor channel.
- **It can't tell whether a definition is right or clear.** It checks that an explanation exists, comes in time, and isn't a stub. A long, confused paragraph passes.
- **It can't spot a new name for an old mistake.** If an agent rephrases around a rejected form, only a reader will notice.
