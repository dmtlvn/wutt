# 0009. Make every judgement call a rule

**Status:** accepted, 2026-11-01

## Context

Every project will disagree with some of wutt's opinions, and new questions keep coming up. Opinions built into the engine can't be switched off one at a time. In the first prototype, a hand-written table of rules also drifted away from what the code did.

## Decision

Each question is a rule with a code, a name, a level (`off`, `warn` or `error`) and sometimes options.

- **One rule is one module.** Its docstring is its documentation, and the examples in the docstring are its tests. The rules reference is generated from them.
- **The engine does the rest:** which rules run, at what level, ignore markers, fixes and output. A rule knows nothing about any of it.
- **A new rule or an option?** A new rule when the question judges a different fact, or when projects will want a different level for it. An option when it only moves a threshold. Never a global mode.
- **Presets** are files of rule levels that a project starts from: `minimal`, `recommended` and `strict`, or a file of its own.
- **Preview.** A new rule runs only in projects that set `preview: true`, so an upgrade doesn't change anyone's results.
- **Plugins** let a project add rules for its own questions, with the same shape and the same tests.

## Consequences

- Adding a rule means adding one file, and its documentation can't drift from its behaviour.
- The catalogue is long. Presets and categories keep it manageable.
- A code never changes its meaning.

## Open questions

- `strict` makes O110 an error. On docs that form one long chain of pages, it fires on nearly every mention: 2,139 times on the first real set of docs. It probably doesn't belong in `strict`.
- O112 checks page settings, which are about more than order. A category for settings may fit better once there are more such rules.
- G103 reports the second of two conflicting terms by file name, which is arbitrary.
