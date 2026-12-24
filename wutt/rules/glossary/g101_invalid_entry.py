from .. import Rule, rule


@rule("G101", "invalid-entry", "error", since="0.9.0")
class InvalidEntry(Rule):
    """A glossary entry fails the schema, or its file name isn't a valid term ID.

    ## Why
    wutt can't check the docs against an entry it can't read, and every link to that term looks
    like a link to an unknown term.

    ## Examples
    ```files fail
    --- docs/glossary/tiler.yaml ---
    name: tiler
    --- docs/index.md ---
    The tiler.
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
        for p in facts.glossary.problems:
            if p.code == "G101":
                yield self.at_line(p.rel, p.line, p.message, term=p.term,
                                   ways=["fix the entry; `wutt config schema --glossary` prints the schema"])
