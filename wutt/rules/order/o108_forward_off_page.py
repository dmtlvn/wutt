from pydantic import Field

from .. import Rule, RuleOptions, rule


@rule("O108", "forward-off-page", "warn", since="0.9.0")
class ForwardOffPage(Rule):
    """A forward mention is resolved only on a later page, not on this one.

    ## Why
    A reader who meets a forward mention expects the explanation soon, not several pages later.
    Projects whose reading order is designed for that can set `allow-descendants`.

    ## Examples
    ```files fail
    --- docs/a.md ---
    The [tiler](fwd:tiler) is covered on the next page.
    --- docs/b.md ---
    ---
    wutt:
      requires: [a.md]
    ---
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    ```
    ```files pass
    --- wutt.yaml ---
    version: 1
    rules:
      forward-off-page: {allow-descendants: true}
    --- docs/a.md ---
    The [tiler](fwd:tiler) is covered on the next page.
    --- docs/b.md ---
    ---
    wutt:
      requires: [a.md]
    ---
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    ```
    ```markdown pass
    The [tiler](fwd:tiler) comes first. The [tiler](def:tiler) splits tensors into tiles.
    ```
    """

    class Options(RuleOptions):
        allow_descendants: bool = Field(False, description="accept a definition on a page that requires this one")

    def check(self, facts):
        if self.opts.allow_descendants:
            return
        for m in facts.forward_mentions():
            site = m.resolution.site
            if site and m.resolution.kind == "descendant" and all(j.group for j in m.justifications):
                yield self.at(m, f"Forward mention of '{m.term}', resolved only on a later page, at "
                              f"{site.where}.",
                              ways=["define it further down this page",
                                    f"or link it instead: {m.as_link()}",
                                    "or allow this project-wide: `forward-off-page: {allow-descendants: true}`"])
