from pydantic import Field

from .. import Rule, RuleOptions, rule


@rule("O110", "distant-inheritance", "off", since="0.9.0")
class DistantInheritance(Rule):
    """A plain mention relies on a definition more than `max-distance` `requires` steps away.

    ## Why
    A page that requires another page relies on everything that page requires, too. Far down a
    chain, the reader may have read the defining page long ago.

    ## Examples
    ```files fail
    --- docs/a.md ---
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    --- docs/b.md ---
    ---
    wutt:
      requires: [a.md]
    ---
    B.
    --- docs/c.md ---
    ---
    wutt:
      requires: [b.md]
    ---
    The tiler runs first.
    ```
    ```files pass
    --- docs/a.md ---
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    --- docs/b.md ---
    ---
    wutt:
      requires: [a.md]
    ---
    B.
    --- docs/c.md ---
    ---
    wutt:
      requires: [b.md, a.md]
    ---
    The tiler runs first.
    ```
    """

    class Options(RuleOptions):
        max_distance: int = Field(1, description="requires steps; 1 means pages listed directly in `requires`")

    def check(self, facts):
        for m in facts.all_mentions():
            js = m.justifications
            if m.kind != "plain" or not js or m.in_heading:
                continue
            if all(j.kind == "inherited" and j.distance > self.opts.max_distance for j in js):
                j = min(js, key=lambda j: j.distance)
                yield self.at(m, f"'{m.term}' is defined on {j.page}, {j.distance} `requires` steps away.",
                              ways=[f"link it: {m.as_link()}", f"or add {j.page} to `requires`"])
