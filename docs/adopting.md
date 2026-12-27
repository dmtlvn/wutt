---
wutt:
  requires: [rules.md]
---
# Adopting wutt

This page shows how to start with docs that exist already, and how to run wutt in CI and before each commit. It also lists what may still change in wutt, and what it can't do. For a new project, [Getting started](getting-started.md) is enough.

## Docs that exist already

With the default settings, only inconsistent data is an error. Docs without any links to terms have almost none, so the first check usually passes. An exception is front matter that isn't valid YAML (O112). Go step by step:

1. **Set up wutt.** Run `wutt init`. If readers should read some pages in order, add `requires` lists to them.
2. **Register the main terms.** Start with the 20 or 30 terms that a newcomer has to learn, and with the names that cause the most confusion.
3. **Solve the warnings,** one page or one rule at a time. For example, `wutt check --select O101 docs/hw` shows one rule for one folder.
4. **Make rules mandatory,** one at a time. Raise each to `error` once the docs satisfy it.

An agent can help with the second step. Ask it to load wutt's [skill](term:skill) and to look for unregistered terms in the docs. It reads the pages in reading order, writes the entries, and collects other spellings as rejected forms. A maintainer then reviews the entries.

wutt has no baseline file, which other linters use to ignore old problems. It doesn't need one, because warnings never fail the check.

## In CI

This command prints the problems in a format that GitHub shows as notes on the changed lines:

```sh
wutt check --output-format github
```

A job for GitHub Actions looks like this:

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

The job fails if there are errors, or if wutt couldn't check the docs, for example because `wutt.yaml` is invalid. Warnings never fail it. The [command reference](reference/cli.md#wutt-check) lists the exit codes.

If the project has a [plugin](writing-rules.md#registering-a-plugin) with its own rules, the job has to register it before the check:

```yaml
      - run: wutt plugin add tools/wutt_local.py --yes
```

## With pre-commit

pre-commit is a tool that runs checks before each Git commit. The rules about reading order need all pages, so these settings check all the docs, and not only the changed files:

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

- `wutt render`, which writes a copy of the docs with ordinary links;
- the setting `term-style: highlight`;
- the Python interface for a project's own rules.

If you rely on one of them, install a fixed version of wutt, and read the changelog before you upgrade.

Your docs depend on the other parts: `wutt.yaml`, the term entries, the links and the ignore markers. Those may change before 1.0 too, but then the changelog says what to do.

## What wutt can't do

These are the limits of wutt. They show what your reviews still have to cover:

- **It only knows registered terms.** `wutt check`, and so CI, can't find a concept that nobody added to the [glossary](term:glossary). The [hooks](term:hook) ask an agent to [look for such names](working-with-agents.md#looking-for-new-terms) in its own text. In a page that a person writes, only a reader finds them.
- **It misses everyday words.** If a form is a common English word, wutt finds it only where a link marks it, unless its entry [says otherwise](managing-the-glossary.md#terms-that-are-everyday-words). So wutt says nothing about "4 channels" if "channel" is a term.
- **It can't tell if a definition is right or clear.** It checks that a definition exists, comes in time, and isn't too short. A long and confusing paragraph passes.
- **It can't find a second wrong name.** If an agent replaces a rejected form with another invented name, only a reader notices.
- **It understands only English.** In other languages, it misses many forms of a word, and takes everyday words for terms.
- **It doesn't read every kind of Markdown.** It knows MkDocs admonitions, content tabs and HTML blocks. It doesn't see what other extensions, macros or included files add. [Writing with terms](writing.md#where-wutt-looks) has the list.
