from ...diagnostics import Edit
from .. import Rule, rule


@rule("O103", "unnecessary-forward", "warn", fix="safe", since="0.9.0")
class UnnecessaryForward(Rule):
    """A forward mention of a term the reader already knows.

    ## Why
    "Explained further on" is misleading when the explanation came earlier. The fix turns the
    `fwd:` link into a `term:` link.

    ## Examples
    ```markdown fail
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.

    Later, the [tiler](fwd:tiler) runs again.
    ```
    ```markdown pass
    The [tiler](fwd:tiler) runs first. The [tiler](def:tiler) splits tensors into tiles.
    ```
    """

    def check(self, facts):
        for m in facts.forward_mentions():
            known = [j for j in m.justifications if not j.group]
            if not known:
                continue
            link = m.link
            edits = [Edit(link.id_start, link.id_start + 3, "term")] if link and link.id_start >= 0 else []
            yield self.at(m, f"'{m.term}' is already known here ({known[0].describe()}), so this doesn't need to be "
                          "a forward mention.", edits=edits, ways=["change `fwd:` to `term:`"])
