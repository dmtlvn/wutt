from .. import Rule, rule


@rule("O107", "unused-requirement", "off", since="0.9.0")
class UnusedRequirement(Rule):
    """A required page passes on no term that this page, or any page after it, uses.

    ## Why
    `requires` tells the reader to read another page first. If nothing from that page is used, the
    requirement only adds reading.

    ## Examples
    ```files fail
    --- docs/a.md ---
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    --- docs/b.md ---
    ---
    wutt:
      requires: [a.md]
    ---
    Nothing from that page.
    ```
    ```files pass
    --- docs/a.md ---
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    --- docs/b.md ---
    ---
    wutt:
      requires: [a.md]
    ---
    The tiler runs first.
    ```
    A hub page that defines nothing, but passes terms on to the pages that require it, is used:
    ```files pass
    --- docs/a.md ---
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    --- docs/hub.md ---
    ---
    wutt:
      requires: [a.md]
    ---
    The overview of the compiler, with nothing to define.
    --- docs/b.md ---
    ---
    wutt:
      requires: [hub.md]
    ---
    The tiler runs first.
    ```
    """

    def check(self, facts):
        for pf in facts.pages.values():
            after = facts.spine.distances(pf.doc_rel)   # this page and every page that inherits through it
            used = {m.term for p in after for m in facts.pages[p].mentions}
            for req in sorted(facts.spine.predecessors(pf.doc_rel)):
                before = facts.spine.distances(req, reverse=True)   # req and every page it requires, transitively
                defined = {m.term for p in before for m in facts.pages[p].mentions if m.kind == "def"}
                if not defined & used:
                    yield self.at_line(pf.rel, pf.page.requires_line, f"This page requires {req}, but neither it nor "
                                       "the pages after it use the terms it defines or passes on.",
                                       ways=[f"remove {req} from `requires`"], context=pf.doc_rel + req)
