from .. import Rule, rule


@rule("G107", "self-referential-summary", "warn", since="0.9.0")
class SelfReferentialSummary(Rule):
    """A summary uses one of the term's own forms.

    ## Why
    A summary is the hover text for readers who haven't met the term yet. "The tiler is the pass
    that tiles" tells them nothing.

    ## Examples
    ```files fail
    --- docs/glossary/tiler.yaml ---
    name: tiler
    summary: The tiler pass of the compiler.
    --- docs/index.md ---
    Nothing here.
    ```
    ```files pass
    --- docs/glossary/tiler.yaml ---
    name: tiler
    summary: The compiler pass that splits tensors into tiles.
    --- docs/index.md ---
    Nothing here.
    ```
    """

    def check(self, facts):
        for t in facts.terms.values():
            if t.contains_form(t.summary):
                yield self.at_term(t, "summary", f"The summary of '{t.id}' uses the term itself.",
                                   ways=["explain the term in other words"])
