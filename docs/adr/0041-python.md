# 0041. wutt is written in Python

**Status:** accepted, 2026-10-30

## Context

wutt runs in three places: in a terminal or CI, in the hooks of an agent after every edit, and as a plugin of MkDocs. Projects can add rules of their own. One person maintains it.

## Decision

wutt is a Python package for version 3.11 or later. Python is the language that its maintainer works in, MkDocs plugins are written in it, and `pip`, `pipx` and `uvx` make a package easy to install.

## Alternatives

- **One binary in Go or Rust,** like Vale, another linter for docs. It would start faster and need no Python. It can come later if enough people use wutt to make it worthwhile.

## Consequences

- **Good:** The MkDocs plugin and a project's own rules use wutt's code directly.
- **Bad:** Each run of a hook starts Python again. After a shell command, that takes about 0.13 seconds in a small project ([0023](0023-shell-edits.md)). A project without Python needs it only for wutt.
- **Risks and follow-ups:** A library that loads slowly slows down every hook, so `CONTRIBUTING.md` says where such an import goes.
- **Revisit if:** the hooks become too slow and the start of Python is the reason, or many users ask for wutt without Python.

## Notes

- **2026-12-26:** Written down. The decision and its reasons are from the first design draft.
