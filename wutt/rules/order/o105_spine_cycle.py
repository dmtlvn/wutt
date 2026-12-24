from .. import Rule, rule


@rule("O105", "spine-cycle", "error", since="0.9.0")
class SpineCycle(Rule):
    """The reading order has a cycle.

    ## Why
    If reading A, then B, then C sends the reader back to A, then A gains nothing from C, and the
    structure is wrong, however natural it felt to write. The spine must be a DAG. Links between
    pages are a separate graph and may form cycles.

    ## Examples
    ```files fail
    --- docs/a.md ---
    ---
    wutt:
      requires: [b.md]
    ---
    A.
    --- docs/b.md ---
    ---
    wutt:
      requires: [a.md]
    ---
    B.
    ```
    ```files pass
    --- docs/a.md ---
    A links to [B](b.md).
    --- docs/b.md ---
    ---
    wutt:
      requires: [a.md]
    ---
    B links back to [A](a.md).
    ```
    """

    def check(self, facts):
        for group, cycle in facts.spine.cycles():
            pf = facts.pages[cycle[0]]
            yield self.at_line(pf.rel, pf.page.requires_line, "Reading-order cycle: " +
                               " → ".join([*cycle, cycle[0]]) + " (each page requires the one before it).",
                               ways=["drop one `requires` edge: a page that needs a later page's content should "
                                     "link to it instead"], context=",".join(group))
