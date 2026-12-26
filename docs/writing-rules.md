---
wutt:
  requires: [rules.md]
---
# Writing rules

Every project eventually has a question about its docs that no built-in rule asks. In wutt, the answer is another rule. This page shows how to write one, for your own project or as a contribution to wutt.

The interface for rules is unstable: any release of wutt may change it. A project with rules of its own should therefore install a fixed version of wutt, and run `wutt rule --test` after each upgrade.

## A rule is one module

A file with a project's own rules is called a [plugin](def:plugin). It is an ordinary Python file, and one plugin can hold several rules. Here is a complete rule that a project could keep in `tools/wutt_local.py`:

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

To use it, list it in `wutt.yaml`, and register it on your computer:

```yaml
plugins: [tools/wutt_local.py]
```

```sh
wutt plugin add tools/wutt_local.py
```

### Registering a plugin

A plugin runs with all your permissions. `wutt.yaml` comes with the repository, so it can only say which plugins the project needs. Whether they may run on your computer is your decision, and `wutt plugin add` is how you make it. The command shows what it is about to register, and asks. Register only a plugin whose source you trust.

wutt copies the plugin to a folder in your home, and runs only that copy. So a new version of the plugin, from you or from a branch that you check out, doesn't run until you register it again. wutt then shows what has changed. The same plugin in another Git worktree or clone needs no second registration.

Everybody who works on the project registers its plugins once, and so does [CI](adopting.md#in-ci). Until then, `wutt check` stops with exit code 2, because a check without some of its rules could pass by mistake. The [agent hooks](term:hook) go on with the other rules and tell you what they left out. Commands that need no rules, such as `wutt scope` and `wutt render`, never run a plugin.

A plugin can have several files. Put them in a folder with an `__init__.py`, which imports the modules with the rules, as in `from . import titles`. Then list and register the folder:

```yaml
plugins: [tools/wutt_local]
```

### Rules from a package

A Python package can bring rules, too. It names the modules that define them in an entry point, which is a list in the package's metadata that other programs can look up. wutt looks for the one called `wutt.rules`. In the package's `pyproject.toml`, it looks like this:

```toml
[project.entry-points."wutt.rules"]
rules = "our_docs_rules"
```

A package needs no registration, because you have installed it yourself. But installing it isn't enough: a project that wants the rules names the package under `plugins`, as it would for pip. A name with a slash, or one that ends in `.py`, is a file or a folder, and any other name is a package:

```yaml
plugins: [tools/wutt_local.py, our-docs-rules]
```

## The parts of a rule

| Part | Purpose |
|---|---|
| `@rule(code, name, default, fix=None, status="stable", since=None)` | The code, which starts with a prefix of capital letters that becomes the rule's category; the kebab-case name; and the default level. `fix` declares a `safe` or `unsafe` fix, and `status="preview"` keeps a new rule off until a project opts in. `since` is for rules that come with wutt, and names the first version that has the rule. |
| The docstring | A one-line summary, a "Why" section and examples. It is the rule's documentation: `wutt rule LOCAL101` prints it. |
| `Options` | Optional. A nested class that extends `RuleOptions`, with typed fields and defaults. `wutt.yaml` sets them under the rule's name, and wutt validates them. They are fields of pydantic, the library wutt validates settings with, and the description in `Field(default, description="...")` shows in the rule's documentation. |
| `check(facts)` | Yields one diagnostic per problem, built with one of the helpers below. |

A rule never decides whether it runs, at what level, or whether a marker silences it. The engine does all of that, the same way for every rule.

If a rule raises an exception, wutt names the rule and the line, and stops with exit code 2. It doesn't leave the rule out and go on, because the result would then look better than it is. A rule can't take the code or the name of one that comes with wutt.

### Reporting a problem

Each helper takes a message, and makes a [diagnostic](term:diagnostic) at one kind of place:

| Helper | Where it points |
|---|---|
| `self.at(mention, message)` | at a mention |
| `self.at_text(page, block, start, end, message)` | at some characters of a block, which is a paragraph, a list item, a table cell or a heading |
| `self.at_link(page, site, message)` | at the text of a link, where `site` is an entry of the page's `page_links`, `broken_links` or `unknown_terms`, which are explained under [Facts](#facts) |
| `self.at_term(term, key, message)` | at a key of a [term entry](term:term_entry), such as `"summary"` |
| `self.at_line(file, line, message)` | at a line of any file |

You can give these as well, by name. `at_link` takes only `ways`, and `at_term` no `edits`:

- `ways` is a list of ways out. Give at least one that the writer can act on.
- `details` is a list of further lines to show under the message.
- `edits` is the fix: a list of `Edit(start, end, replacement)` from `wutt.diagnostics`, with offsets in the page's `source`. Declare in `@rule` whether the fix is safe.

If a page can have the same problem many times, set `group` on the diagnostic, for example to the term's ID. wutt then reports the first one of each group on a page and counts the others. `more` says what it counts, such as `"mention"`.

A rule about the [ignore markers](term:ignore_marker) themselves extends `MarkerRule` instead of `Rule`, and has a method `check_markers(facts, unused)` instead of `check`. `unused` holds the markers that silenced nothing. Such a rule runs after all others, and no marker can silence it.

## Facts

A rule doesn't read files or parse Markdown. It reads the [facts](def:facts): one shared model that wutt builds once per run, and that every rule queries. They include:

- the glossary: terms, forms, [rejected forms](term:rejected_form) and deprecations;
- the pages: blocks of text, sections, headings, links and ignore markers, from Markdown and HTML alike;
- every mention, with its kind, position and whether it is highlighted;
- for every mention, its justifications, and for every forward mention, where it is resolved;
- three graphs: the reading order, the links between pages, and which definitions rely on which terms.

These are the parts to rely on:

| Name | What it is |
|---|---|
| `facts.pages` | every page by its path in the docs folder, with its `mentions`, its `page_links`, links to pages that don't exist (`broken_links`), links to terms that don't exist (`unknown_terms`) and rejected forms (`rejects`). Its `page` has the text of the file (`source`) and the `blocks`. |
| `facts.terms` | every term by its ID, with `name`, `summary`, `forms`, rejected forms (`rejects`), `deprecated`, and the ID of the term to use instead (`replaced_by`) |
| `facts.definitions` | the definitions of each term, by its ID |
| `facts.all_mentions()`, `facts.forward_mentions()` | the mentions on all pages |
| `facts.spine` | the graph of the reading order, from each page to those that require it |
| `facts.link_graph` | the graph of links, from each page to those it links to |
| `facts.concept_graph` | the graph of definitions, from each term to those whose definition uses it |
| `facts.ancestors(path)`, `facts.descendants(path)` | the pages before and after a page in the reading order. For each path, it gives the number of `requires` steps in between. |

A mention has a `term`, which is its ID, a `kind` (`"def"`, `"term"`, `"fwd"`, `"link"` for a [page link](term:page_link), or `"plain"`), its `page` and `block`, the words as they stand in the text (`surface`), and its `justifications`. For a forward mention, `resolution` says where the explanation is. `known`, `highlighted` and `in_heading` are true or false: `known` means that there is at least one justification. The package has type annotations, so an editor can show the rest.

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
