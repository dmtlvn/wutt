from .. import Rule, rule


@rule("G102", "bad-deprecation", "error", since="0.9.0")
class BadDeprecation(Rule):
    """`deprecated` names a term that doesn't exist, or one that is deprecated itself.

    ## Why
    A deprecated term points readers and fixes to its replacement. A replacement that is missing
    or retired leads nowhere.

    ## Examples
    ```files fail
    --- docs/glossary/old_unit.yaml ---
    name: dataflow unit
    summary: The old name for the arithmetic queue.
    deprecated: compute_queue
    --- docs/index.md ---
    Nothing here.
    ```
    ```files pass
    --- docs/glossary/old_unit.yaml ---
    name: dataflow unit
    summary: The old name for the arithmetic queue.
    deprecated: compute_queue
    --- docs/glossary/compute_queue.yaml ---
    name: compute queue
    summary: The instruction queue that holds arithmetic instructions.
    --- docs/index.md ---
    Nothing here.
    ```
    """

    def check(self, facts):
        for t in facts.terms.values():
            new = t.replaced_by
            if new is None:
                continue
            if new not in facts.terms:
                yield self.at_term(t, "deprecated", f"'{t.id}' is deprecated in favour of '{new}', which "
                                   "doesn't exist.",
                                   ways=["correct the ID", "or use `deprecated: true` if there is no replacement"])
            elif facts.terms[new].deprecated:
                yield self.at_term(t, "deprecated", f"'{t.id}' is deprecated in favour of '{new}', which is "
                                   "deprecated too.", ways=[f"point `deprecated` at the term that replaced '{new}'"])
