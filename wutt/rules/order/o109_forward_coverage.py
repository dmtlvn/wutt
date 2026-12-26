from typing import Literal

from pydantic import Field

from .. import Rule, RuleOptions, rule

RANK = {"block": 0, "section": 1, "page": 2}


@rule("O109", "forward-coverage", "warn", since="0.9.0")
class ForwardCoverage(Rule):
    """A plain mention relies on a forward mention outside the allowed `scope`.

    ## Why
    A forward mention tells the reader an explanation is coming. The further a plain mention is
    from it, the less likely the reader still remembers the promise.

    ## Examples
    ```markdown fail
    The [tiler](fwd:tiler) is described below.

    Before that, note that the tiler runs first.

    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    ```
    ```markdown pass
    The [tiler](fwd:tiler) is described below, and the tiler runs first.

    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    ```
    """

    class Options(RuleOptions):
        scope: Literal["block", "section", "page"] = Field("block", description="how far a forward mention may reach")

    def check(self, facts):
        limit = RANK[self.opts.scope]
        for m in facts.all_mentions():
            js = m.justifications
            if m.kind != "plain" or not js or m.in_heading:
                continue
            if all(j.kind == "announced" and RANK[j.scope] > limit for j in js):
                yield self.at(m, f"'{m.term}' is only announced by a forward mention in an earlier "
                              f"{'section' if js[0].scope == 'page' else 'paragraph'}, at line {js[0].source.pos[0]}.",
                              ways=[f"link this mention: {m.as_link()}",
                                    "or move the definition before it",
                                    f"or widen the rule: `forward-coverage: {{scope: {js[0].scope}}}`"])
