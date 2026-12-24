# 0019. Skip folders that never hold docs

**Status:** accepted, 2026-12-24

## Context

Some projects keep their pages next to the code and set `docs: .`, so the docs folder is the whole project. wutt then also read the pages of installed packages, in `node_modules` and in Python virtual environments, and the instructions in `.claude`. It reported problems that nobody in the project could fix, and `wutt check --fix` would have rewritten the packages' files.

## Decision

- **Installed packages, `.git` and `.wutt` are never read, fixed or rendered.** Installed packages are folders called `node_modules` and any folder with a `pyvenv.cfg`, which marks a Python virtual environment whatever its name is.
- **Other folders whose name starts with a dot are not read,** unless `exclude` brings one back with a pattern such as `!.github/`. `wutt render` still copies them, because site generators such as VitePress keep their settings there.
- **Everything else is read.** A folder called `build` or `dist` may hold generated files, but it may also hold the pages about building and distributing. Leaving pages out silently is worse than reading too many, which shows in the report at once.

## Alternatives

- **Follow `.gitignore`.** It would also catch generated sites. But a project may want to check generated pages that it doesn't commit, and Git reads its patterns from several places, some of them outside the project, so the same docs could give different results on two machines.
- **Default patterns in `exclude`.** A project that sets its own `exclude` would lose them without noticing.

## Consequences

- A project with `docs: .` has to list a generated site, such as `site/`, under `exclude`.
- A page in a hidden folder is skipped silently. The last line of `wutt check` says how many pages wutt read.
