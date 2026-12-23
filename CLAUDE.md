# wutt

wutt is a linter for documentation. It checks docs against a glossary, so that agents don't leave terms unexplained or invent names. `docs/index.md` explains it in two minutes.

@CONTRIBUTING.md

## For Claude

- **Checks run by themselves.** A hook lints each Python file you edit, and wutt's own hook checks each page. When you stop, `tools/check.py` runs if the source changed. Run it yourself before you say something works.
- **Read the decision record first.** `docs/adr/README.md` lists them. If a task contradicts one, say so before you write code.
- **Load a skill when it fits:** `wutt` before you write in `docs/`, `new-rule` before you add or change a rule.
- **Don't update a snapshot to make a test pass.** Say what changed in the wording, and why.
- **Try commands for real,** in a throwaway folder outside this repo. The tests of the core are good, and bugs have hidden in what a user types and sees.
- **Work on a branch and open a pull request.** Never push to `main`, and leave merging to the maintainer.
- **Ask before you** add a dependency, remove a command or a rule, or change the format of `wutt.yaml`, a term entry or the markup. Other people's docs depend on those.
