# wutt

wutt is a linter for documentation. It checks docs against a glossary, so that agents don't leave terms unexplained or invent names. `docs/index.md` explains it in two minutes.

@CONTRIBUTING.md

## For Claude

- **Checks run by themselves.** A hook lints each Python file you edit, and wutt's own hook checks each page. When you stop, `tools/check.py` runs if the source changed. Run it yourself before you say something works.
- **Read the decision record first.** `docs/adr/README.md` lists them. If a task contradicts one, say so before you write code.
- **Load a skill when it fits:** `wutt` before you write in `docs/`, `new-rule` before you add or change a rule, `adr` before you write, change or review a decision record.
- **Don't update a snapshot to make a test pass.** Say what changed in the wording, and why.
- **Try commands for real,** in a throwaway folder outside this repo. The tests of the core are good, and bugs have hidden in what a user types and sees.
- **Ask before you** add a dependency, remove a command or a rule, or change the format of `wutt.yaml`, a term entry or the markup. Other people's docs depend on those.

## OPS

GitHub enforces the rules for `main`, but lets @dmtlvn bypass them in a pull request. You work under that account, so it won't always stop you. Follow the rules anyway.

- **`main` changes only through a pull request.** Work on a branch. Never push to `main`, not even a small fix, and never force-push or delete it.
- **The maintainer, @dmtlvn, approves and merges.** Never merge a pull request yourself, and don't turn on auto-merge. Only @dmtlvn may bypass these rules.
- **The "CI passed" check has to be green** before a pull request is ready. After you push, wait for it and fix what fails.
- **Squash merges only.** The title and description of the pull request become the commit message, so keep both true to the final change.
- **A `v*` tag publishes a release.** Never create or push one unless @dmtlvn asks for that release. CONTRIBUTING.md has the steps.
