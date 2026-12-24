from .. import Rule, rule


@rule("D104", "definition-cycle", "warn", since="0.9.0")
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
        for group, cycle in facts.concept_graph.cycles():
            if len(group) < 2:
                continue
            site = facts.definitions[cycle[0]][0]
            yield self.at(site, "Circular definitions: " + " → ".join([*cycle, cycle[0]]) +
                          " (each definition relies on the one before it).",
                          ways=["define these terms together in one paragraph",
                                "or rewrite one definition so it doesn't rely on the next term"])
