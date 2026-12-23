from .. import Rule, rule


@rule("O105", "spine-cycle", "error")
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
        if not facts.spine.has_cycle():
            return
        import networkx as nx
        g = facts.spine.to_networkx()
        for comp in nx.strongly_connected_components(g):
            node = min(comp)
            if len(comp) == 1 and not g.has_edge(node, node):
                continue
            cycle = [u for u, _ in nx.find_cycle(g.subgraph(comp), source=node)]
            pf = facts.pages[node]
            yield self.at_line(pf.rel, pf.page.requires_line, "Reading-order cycle: " +
                               " → ".join([*cycle, cycle[0]]) + " (each page requires the one before it).",
                               ways=["drop one `requires` edge: a page that needs a later page's content should "
                                     "link to it instead"], context=",".join(sorted(comp)))
