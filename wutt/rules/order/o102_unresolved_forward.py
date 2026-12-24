from .. import Rule, rule


@rule("O102", "unresolved-forward", "warn", since="0.9.0")
class UnresolvedForward(Rule):
    """A forward mention is never resolved later in reading order.

    ## Why
    A forward mention promises the reader an explanation further on. Here none follows: not later
    on the page, and not on any page that requires this one.

    ## Examples
    ```markdown fail
    The [tiler](fwd:tiler) is never explained.
    ```
    ```markdown pass
    The [tiler](fwd:tiler) comes first. The [tiler](def:tiler) splits tensors into tiles.
    ```
    """

    def check(self, facts):
        for m in facts.forward_mentions():
            if m.resolution.kind not in ("elsewhere", "none"):
                continue
            if any(not j.group for j in m.justifications):
                continue  # already known: O103 reports it instead
            site = m.resolution.site
            if site is None:
                detail = f"'{m.term}' has no definition site."
            else:
                detail = (f"It is defined at {site.where}, which a reader of this page doesn't reach "
                          "by reading on.")
            yield self.at(m, f"Forward mention of '{m.term}', but no definition follows.", details=[detail],
                          ways=["define it further down this page",
                                f"or link it instead: [{m.surface}](term:{m.term})"])
