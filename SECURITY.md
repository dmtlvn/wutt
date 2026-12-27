# Security

## Reporting a vulnerability

Please report it in private, with GitHub's [private vulnerability reporting](https://github.com/dmtlvn/wutt/security/advisories/new), not in a public issue. Say which version you use, what you did, and what happened. A small project that shows the problem helps most.

wutt has one maintainer, so please allow a few days for an answer. A fix goes into the next release, and older releases don't get it.

## What counts as a vulnerability

wutt runs on files that somebody else may have written, such as the docs in a pull request. These shouldn't be able to do harm, so please report it if:

- a page, a term entry, `wutt.yaml`, the cache in `.wutt/` or a repository's own Git settings can make wutt run code, apart from the plugins that you registered or installed
- wutt changes, deletes or publishes a file that it has no business with, for example through a symlink
- text from a page or a term entry can add lines to wutt's output that look like its own, or hide something in it
- a page or a term entry can keep wutt busy for minutes or use up the computer's memory, for example with a regular expression
- a file that comes with a repository, such as the cache in `.wutt/`, can keep `wutt check` from reporting a problem that the settings and the ignore markers don't exempt

## What isn't one

**Plugins run code.** The `plugins` setting in `wutt.yaml` names Python files and installed packages with a project's own rules. wutt runs such a file only after you have registered it on your computer with `wutt plugin add`, and only as long as it doesn't change. It runs a package if you have installed it and the setting names it. What a plugin does that you registered or installed is up to its author and you.

**HTML in the docs stays HTML.** A Markdown page may contain any HTML, also a script, and `wutt render` and the MkDocs plugin pass it on, as site generators do. Whoever can change the docs can change what the site does.
