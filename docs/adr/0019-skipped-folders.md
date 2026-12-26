# 0019. wutt never reads installed packages, and reads hidden folders only on request

**Status:** accepted, 2026-12-24

## Context

Some projects keep their pages next to the code and set `docs: .`, so the docs folder is the whole project. wutt then also read the pages of installed packages, in `node_modules` and in Python virtual environments, and the instructions in `.claude`. It reported problems that nobody in the project could fix, and `wutt check --fix` would have rewritten the packages' files.

## Decision

- **Installed packages, `.git` and `.wutt` are never read, fixed or rendered.** Installed packages are folders called `node_modules` and any folder with a `pyvenv.cfg`, which marks a Python virtual environment whatever its name is.
- **Other folders whose name starts with a dot are not read,** unless `exclude` brings one back with a pattern such as `!.github/`. `wutt render` still copies them, because site generators such as VitePress keep their settings there.
- **Everything else is read.** A folder called `build` or `dist` may hold generated files, but it may also hold the pages about building and distributing. It is worse to leave out pages without a word than to read too many, which shows in the report at once.

## Alternatives

- **Follow `.gitignore`.** It would also catch generated sites. But a project may want to check generated pages that it doesn't commit, and Git reads its patterns from several places, some of them outside the project, so the same docs could give different results on two computers.
- **Default patterns in `exclude`.** A project that sets its own `exclude` would lose them without noticing.

## Consequences

- **Good:** `docs: .` works without a list of folders to leave out, and `--fix` can't change an installed package.
- **Bad:** A project with `docs: .` has to list a generated site, such as `site/`, under `exclude`.
- **Risks and follow-ups:** wutt doesn't say that it skipped a page in a hidden folder. The last line of `wutt check` says how many pages it read.
- **Revisit if:** many projects exclude the same folder by hand.

## Notes

- **2026-12-26:** Moved to the template of [0030](0030-which-decisions-get-a-record.md). The decision is the same. The earlier text is in commit `a4b946f`.
