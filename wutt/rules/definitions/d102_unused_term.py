from .. import Rule, rule


@rule("D102", "unused-term", "warn", since="0.9.0")
class UnusedTerm(Rule):
    """A glossary term is never mentioned in the docs.

    ## Why
    An unused entry is either a term the docs forgot to explain, or a stale entry nobody needs.
    Deprecated terms are exempt.

    ## Examples
    ```files fail
    --- docs/glossary/tiler.yaml ---
    name: tiler
    summary: The compiler pass that splits tensors into tiles.
    --- docs/index.md ---
    Nothing here.
    ```
    ```files pass
    --- docs/glossary/tiler.yaml ---
    name: tiler
    summary: The compiler pass that splits tensors into tiles.
    --- docs/index.md ---
    The tiler.
    ```
    """

    def check(self, facts):
        used = {m.term for m in facts.all_mentions()}
        for t in facts.terms.values():
            if t.id not in used and not t.deprecated:
                yield self.at_term(t, "name", f"'{t.id}' is never mentioned in the docs.",
                                   ways=["explain it where it belongs", "or remove the entry"])
