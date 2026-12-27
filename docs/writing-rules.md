---
wutt:
  requires: [rules.md]
---
# Writing rules

If your project has a question about its docs that no rule of wutt asks, you can write a rule for it. This page shows how, for your own project or as a contribution to wutt.

The interface for rules is unstable: any release of wutt may change it. So install a fixed version of wutt, and run `wutt rule --test` after each upgrade.

## A rule is one module

A [plugin](def:plugin) is a Python file with a project's own rules. One plugin can have several rules. The MkDocs plugin of wutt is something else, which [Publishing the docs](publishing.md) describes.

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

To use it, list it in `wutt.yaml`, and register it on your computer:

```yaml
plugins: [tools/wutt_local.py]
```

```sh
wutt plugin add tools/wutt_local.py
```

### Registering a plugin

A plugin runs with all your permissions. `wutt.yaml` comes with the repository, so it can only say which plugins the project needs. You decide if they may run on your computer, with `wutt plugin add`. The command shows what it is about to register, and asks. Register only a plugin whose source you trust.

wutt copies the plugin to a folder in your home, and runs only that copy. So a new version of the plugin, from you or from a branch that you check out, doesn't run until you register it again. wutt then shows what has changed. The same plugin in another Git worktree or clone needs no second registration.

Everybody who works on the project registers its plugins once, and so does [CI](adopting.md#in-ci). Until then, `wutt check` stops with exit code 2, because a check without some of its rules could pass by mistake. The [agent hooks](term:hook) go on with the other rules and tell you what they left out. Commands that need no rules, such as `wutt scope` and `wutt render`, never run a plugin.

A plugin can have several files. Put them in a folder with an `__init__.py`, which imports the modules with the rules, as in `from . import titles`. Then list and register the folder:

```yaml
plugins: [tools/wutt_local]
```

### Rules from a package

A Python package can bring rules, too. It names the modules with the rules in an entry point, a list in the package's metadata that other programs can read. wutt reads the one called `wutt.rules`. In the `pyproject.toml` of the package, it looks like this:

```toml
[project.entry-points."wutt.rules"]
rules = "our_docs_rules"
```

A package needs no registration, because you have installed it yourself. But wutt uses its rules only in a project that names the package under `plugins`, with the name that pip uses. A name with a slash, or one that ends in `.py`, is a file or a folder. Any other name is a package:

```yaml
plugins: [tools/wutt_local.py, our-docs-rules]
```

## The parts of a rule

| Part | Purpose |
|---|---|
| `@rule(code, name, default, fix=None, status="stable", since=None)` | `code` is capital letters and a number, and the letters become the category of the rule. `name` is in lower case, with hyphens. `default` is the default level. `fix` says that the rule has a `safe` or an `unsafe` fix. `status="preview"` makes it a [preview rule](term:preview_rule). `since` is for rules that come with wutt, and names the first version with the rule. |
| The docstring | A summary in one line, a "Why" section and examples. This is the documentation of the rule, which `wutt rule LOCAL101` prints. |
| `Options` | Optional: a nested class that extends `RuleOptions`, with a field for each option. [Options](#options) has an example. |
| `check(facts)` | Yields a [diagnostic](term:diagnostic) for each problem, made with one of the helpers below |

A rule doesn't decide if it runs, at what level, or if an [ignore marker](term:ignore_marker) applies. wutt does that, in the same way for every rule.

If a rule raises an exception, wutt names the rule and the line, and stops with exit code 2. If it went on without the rule, the result would look better than it is. A rule can't have the code or the name of one that comes with wutt.

### Options

A project can set the options of a rule in `wutt.yaml`. This rule has one option, and also a fix. It reports words that the project avoids:

````python
import re

from pydantic import Field

from wutt.diagnostics import Edit
from wutt.rules import Rule, RuleOptions, rule


@rule("LOCAL102", "avoid-words", "warn", fix="unsafe")
class AvoidWords(Rule):
    """A page uses a word that the project avoids.

    ## Why
    Short, common words are easier to read.

    ## Examples
    ```files fail
    --- wutt.yaml ---
    version: 1
    rules:
      avoid-words: {words: {utilize: use}}
    --- docs/index.md ---
    Loads utilize the DMA queue.
    ```
    ```files pass
    --- wutt.yaml ---
    version: 1
    rules:
      avoid-words: {words: {utilize: use}}
    --- docs/index.md ---
    Loads use the DMA queue.
    ```
    """

    class Options(RuleOptions):
        words: dict[str, str] = Field({}, description="words to avoid, each with a better one")

    def check(self, facts):
        for pf in facts.pages.values():
            for block in pf.page.blocks:
                for word, better in self.opts.words.items():
                    for found in re.finditer(rf"\b{re.escape(word)}\b", block.text):
                        start, end = block.source_span(*found.span())
                        yield self.at_text(pf, block, *found.span(), f"Avoid '{word}'.",
                                           ways=[f"write '{better}'"],
                                           edits=[Edit(start, end, better)])
````

A project then sets the option under the name of the rule:

```yaml
rules:
  avoid-words:
    words: {utilize: use}
```

The fields are those of pydantic, the library that wutt uses to validate settings. The `description` shows in the documentation of the rule.

### Reporting a problem

Each helper takes a message, and makes a diagnostic at one kind of place:

| Helper | Where it points |
|---|---|
| `self.at(mention, message)` | at a mention |
| `self.at_text(page, block, start, end, message)` | at some characters of a block, which is a paragraph, a list item, a table cell or a heading |
| `self.at_link(page, site, message)` | at the text of a link. `site` comes from the `page_links`, `broken_links` or `unknown_terms` of the page, which [Facts](#facts) explains. |
| `self.at_term(term, key, message)` | at a key of a [term entry](term:term_entry), such as `"summary"` |
| `self.at_line(file, line, message)` | at a line of any file |

You can give these as well, by name. `at_link` takes only `ways`, and `at_term` no `edits`:

- `ways` is a list of [ways out](term:way_out). Give at least one that the writer can act on.
- `details` is a list of further lines to show under the message.
- `edits` is the fix: a list of `Edit(start, end, replacement)` from `wutt.diagnostics`. `start` and `end` are positions in the `source` of the page, which `block.source_span(start, end)` gives for a part of a block. Set `fix` in `@rule` to say if the fix is safe.

If a page can have the same problem many times, set `group` on the diagnostic, for example to the ID of the term. wutt then reports only the first one of each group on a page, and counts the others. `more` says what it counts, such as `"mention"`.

A rule about the ignore markers themselves extends `MarkerRule` instead of `Rule`, and has a method `check_markers(facts, unused)` instead of `check`. `unused` has the markers that ignored nothing. Such a rule runs after all others, and no marker can ignore it.

## Facts

A rule doesn't read files or parse Markdown. It reads the [facts](def:facts): one model of the docs that wutt builds once in each run, for all rules. It has:

- the glossary: terms, forms, [rejected forms](term:rejected_form) and deprecations;
- the pages: blocks of text, sections, headings, links and ignore markers, from Markdown and HTML alike;
- every mention, with its kind and position;
- the justifications of every mention, and for every forward mention, where the explanation is;
- three graphs: the reading order, the links between pages, and the terms that each definition uses.

These are the parts to rely on:

| Name | What it is |
|---|---|
| `facts.pages` | every page by its path in the docs folder. It has its `mentions` and its `page_links`. `broken_links` are links to pages that don't exist, `unknown_terms` are links to terms that don't exist, and `rejects` are rejected forms. Its `page` has the text of the file (`source`) and the `blocks`. |
| `facts.terms` | every term by its ID, with `name`, `summary`, `forms`, rejected forms (`rejects`), `deprecated`, and the ID of the term to use instead (`replaced_by`) |
| `facts.definitions` | the definitions of each term, by its ID |
| `facts.all_mentions()`, `facts.forward_mentions()` | the mentions on all pages |
| `facts.spine` | the graph of the reading order, from each page to those that require it |
| `facts.link_graph` | the graph of links, from each page to those it links to |
| `facts.concept_graph` | the graph of definitions, from each term to those whose definition uses it |
| `facts.ancestors(path)`, `facts.descendants(path)` | the pages before and after a page in the reading order. For each path, it gives the number of `requires` steps in between. |

A mention has a `term`, which is its ID, and a `kind`: `"def"`, `"term"`, `"fwd"`, `"link"` for a [page link](term:page_link), or `"plain"`. `page` and `block` say where it is, and `surface` has its words as they are in the text. `justifications` has the reasons why the reader may know the term. For a forward mention, `resolution` says where the explanation is. Three fields are true or false. `known` means that there is at least one justification, `highlighted` that the mention is a highlight, and `in_heading` that it is in a heading. The package has type annotations, so an editor can show the rest.

The facts say what is in the docs, and the rules judge it. So a new question usually needs only a new rule. If a rule for wutt itself needs a new fact, add the fact to the model, so that other rules can use it too.

## Examples are tests

wutt can run the examples in the docstring as tests. The rule must report a block marked `fail`, and must not report a block marked `pass`. `wutt rule LOCAL101 --test` runs them:

```text
$ wutt rule LOCAL101 --test
LOCAL101 title-term-elsewhere: 2 examples ok
```

Each rule needs at least one example of each kind. `wutt rule --test` runs the examples of every rule, also those of plugins. They use a small glossary with terms such as "tiler", "compute queue" and "DMA queue".

An example that needs several files uses `files` instead of `markdown`. Each file starts with a line that has its path. The files can also be term entries and a `wutt.yaml`:

````markdown
```files pass
--- docs/a.md ---
The [tiler](def:tiler) is the compiler pass that splits each tensor into tiles.
--- docs/b.md ---
---
wutt:
  requires: [a.md]
---
The tiler runs first.
```
````

If an example has a term entry of its own, it doesn't get the small glossary.

## A rule or an option?

If you contribute to wutt, choose between the two like this:

- **Write a new rule** if the question judges a different fact, or if projects will want a different level for it. For example, O108 and O109 both judge forward mentions, but a project may accept one and forbid the other.
- **Add an option to a rule** if the question only changes a limit, such as the number of words in D101.
- **Don't add a setting that changes how wutt reads the docs.** Only three settings do that: the section level, the style of term links, and the limits for matching.
