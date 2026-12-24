from .. import Rule, rule


@rule("R102", "duplicate-definition", "error", since="0.9.0")
class DuplicateDefinition(Rule):
    """A term has more than one definition site.

    ## Why
    Links, tooltips and reading-order checks all need to know where a term is explained. Two
    definitions also tend to drift apart.

    ## Examples
    ```files fail
    --- docs/a.md ---
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    --- docs/b.md ---
    The [tiler](def:tiler) is a compiler pass.
    ```
    ```files pass
    --- docs/a.md ---
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    --- docs/b.md ---
    The [tiler](term:tiler) is a compiler pass.
    ```
    """

    def check(self, facts):
        for term_id, sites in facts.definitions.items():
            for extra in sites[1:]:
                yield self.at(extra, f"'{term_id}' is already defined at {sites[0].where}.",
                              ways=[f"link to that definition instead: [{extra.surface}](term:{term_id})"])
