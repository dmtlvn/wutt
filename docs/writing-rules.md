---
wutt:
  requires: [rules.md]
---
# Writing rules

Every project eventually has a question about its docs that no built-in rule asks. In wutt, the answer is another rule. This page shows how to write one, as a local plugin or as a contribution to wutt.

The interface for rules is unstable: any release of wutt may change it. A project with rules of its own should therefore install a fixed version of wutt, and run `wutt rule --test` after each upgrade.

## A rule is one module

Here is a complete rule that a project could keep in `tools/wutt_local.py`:

````python
from wutt.rules import Rule, rule


@rule("LOCAL101", "title-term-elsewhere", "warn")
class TitleTermElsewhere(Rule):
    """A page's title names a term that the page doesn't define.

    ## Why
    A reader expects the page titled "Memory banks" to be the one that explains memory banks.

    ## Examples
    ```markdown fail
    # The tiler

    The [tiler](term:tiler) is explained elsewhere.
    ```
    ```markdown pass
    # The tiler

    The [tiler](def:tiler) is the compiler pass that splits each tensor into tiles.
    ```
    """

    def check(self, facts):
        for pf in facts.pages.values():
            defined = {m.term for m in pf.mentions if m.kind == "def"}
            for m in pf.mentions:
                if m.block.heading == 1 and m.term not in defined:
                    yield self.at(m, f"The title names '{m.term}', but this page doesn't define it.",
                                  ways=["define it on this page", "or retitle the page"])
````

To load it, list it in `wutt.yaml`:

```yaml
plugins: [tools/wutt_local.py]
```

A plugin is Python code, and every wutt command in the project runs it, including the [agent hooks](term:hook). So review `plugins` in a repository you don't know before running wutt there, as you would its build scripts.

A Python package can register rules the same way, through the `wutt.rules` entry point. The parts of a rule:

| Part | Purpose |
|---|---|
| `@rule(code, name, default, fix=None, status="stable", since=None)` | The code, which starts with a prefix of capital letters that becomes the rule's category; the kebab-case name; and the default level. `fix` declares a `safe` or `unsafe` fix, and `status="preview"` keeps a new rule off until a project opts in. `since` is for rules that come with wutt, and names the first version that has the rule. |
| The docstring | A one-line summary, a "Why" section and examples. It is the rule's documentation: `wutt rule LOCAL101` prints it. |
| `Options` | Optional. A nested class with typed fields and defaults, which `wutt.yaml` sets under the rule's name and wutt validates. |
| `check(facts)` | Yields one diagnostic per problem, built with helpers such as `self.at(mention, message, ways=[...])`. A fix is a list of edits on the diagnostic. |

A rule never decides whether it runs, at what level, or whether a marker silences it. The engine does all of that, the same way for every rule.

If a rule raises an exception, wutt names the rule and the line, and stops with exit code 2. It doesn't leave the rule out and go on, because the result would then look better than it is. A rule can't take the code or the name of one that comes with wutt.

## Facts

A rule doesn't read files or parse Markdown. It reads the [facts](def:facts): one shared model that wutt builds once per run, and that every rule queries. They include:

- the glossary: terms, forms, rejected forms and deprecations;
- the pages: blocks of text, sections, headings, links and ignore markers, from Markdown and HTML alike;
- every mention, with its kind, position and whether it is highlighted;
- for every mention, its justifications, and for every forward mention, where it is resolved;
- three graphs: the reading order, the links between pages, and which definitions rely on which terms.

The model records what is there, and the rules judge it. So a new question usually needs only a new rule over facts that already exist. A question that needs a new fact adds it to the shared model, where other rules can use it too.

## Examples are tests

The examples in the docstring are executable. A block marked `fail` must make the rule fire, and a block marked `pass` must not. `wutt rule LOCAL101 --test` runs them:

```text
$ wutt rule LOCAL101 --test
LOCAL101 title-term-elsewhere: 2 examples ok
```

`wutt rule --test` runs the examples of every rule, plugins included, and wutt's own test suite does the same for its built-in rules. So every rule has documentation and tests, and the two can't drift apart. Examples run against a small example glossary of NPU terms. An example that needs more uses the `files` format, where each file starts with a line such as `--- docs/a.md ---`, and can include glossary entries and a `wutt.yaml`.

## A rule or an option?

As questions pile up, each one needs a home:

- **A new rule** when the question judges a different fact, or when projects will want a different level for it. Where a forward mention is resolved (O108) and how far it reaches in plain text (O109) are separate rules, because a project may accept one and forbid the other.
- **An option on an existing rule** when the question only moves a threshold on the same fact, such as the depth in O104 or the word count in D101.
- **Never a global mode.** How wutt reads the docs is the same for every project, apart from three settings: the section level, whether term links are rendered as links, and the matching limits.
