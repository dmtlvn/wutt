from .. import Rule, rule


@rule("D104", "definition-cycle", "warn")
class DefinitionCycle(Rule):
    """Definitions refer to each other in a cycle.

    ## Why
    If the tiler is explained through the planner, and the planner through the tiler, a reader
    can't learn either. Terms that really depend on each other belong in one paragraph, where they
    count as defined together.

    ## Examples
    ```files fail
    --- docs/a.md ---
    The [tiler](def:tiler) is the pass that runs after the [compute queue](term:compute_queue) fills up.
    --- docs/b.md ---
    The [compute queue](def:compute_queue) is the queue that the [tiler](term:tiler) fills with work.
    ```
    ```files pass
    --- docs/a.md ---
    The [tiler](def:tiler) and the [compute queue](def:compute_queue) work together: the tiler fills the
    compute queue with arithmetic instructions.
    ```
    """

    def check(self, facts):
        if not facts.concept_graph.has_cycle():
            return
        import networkx as nx
        g = facts.concept_graph.to_networkx()
        for comp in nx.strongly_connected_components(g):
            if len(comp) < 2:
                continue
            start = min(comp)
            cycle = [u for u, _ in nx.find_cycle(g.subgraph(comp), source=start)]
            site = facts.definitions[start][0]
            yield self.at(site, "Circular definitions: " + " → ".join([*cycle, cycle[0]]) +
                          " (each definition relies on the one before it).",
                          ways=["define these terms together in one paragraph",
                                "or rewrite one definition so it doesn't rely on the next term"])
