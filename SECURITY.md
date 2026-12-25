# Security

## Reporting a vulnerability

Please report it in private, with GitHub's [private vulnerability reporting](https://github.com/dmtlvn/wutt/security/advisories/new), not in a public issue. Say which version you use, what you did, and what happened. A small project that shows the problem helps most.

wutt has one maintainer, so please allow a few days for an answer. A fix goes into the next release, and older releases don't get it.

## What counts as a vulnerability

wutt runs on files that somebody else may have written, such as the docs in a pull request. These shouldn't be able to do harm, so please report it if:

- a page, a term entry, `wutt.yaml` or the cache in `.wutt/` can make wutt run code, apart from the plugins described below
- wutt changes or deletes a file that it has no business with
- a page or a term entry can keep wutt busy for minutes, for example with a regular expression

## What isn't one

**Plugins run code.** The `plugins` setting in `wutt.yaml` names Python files with a project's own rules. Every wutt command that reads the docs runs them, and so do wutt's hooks for coding agents. Before you run wutt in a project you don't trust, look at that setting, as you would look at its build scripts.

wutt also loads rules from installed Python packages that offer them.

**HTML in the docs stays HTML.** A Markdown page may contain any HTML, also a script, and `wutt render` and the MkDocs plugin pass it on, as site generators do. Whoever can change the docs can change what the site does.
