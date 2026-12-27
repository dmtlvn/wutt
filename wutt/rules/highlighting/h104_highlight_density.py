from pydantic import Field

from .. import Rule, RuleOptions, Scope, by_scope, rule


@rule("H104", "highlight-density", "off", since="0.9.0")
class HighlightDensity(Rule):
    """A scope has more than `max` highlights in total.

    ## Why
    When everything is marked, nothing stands out. Too many highlights in one section usually
    means the section introduces too much at once, or repeats links it doesn't need.

    ## Examples
    ```files fail
    --- wutt.yaml ---
    version: 1
    rules:
      highlight-density: {max: 2}
    --- docs/index.md ---
    The [tiler](term:tiler) feeds the [compute queue](term:compute_queue) and the
    [DMA queue](term:dma_queue).
    ```
    ```markdown pass
    The [tiler](term:tiler) feeds two queues.
    ```
    """

    class Options(RuleOptions):
        scope: Scope = Field("section", description="where to count: each `page` or each `section`")
        max: int = Field(10, description="how many highlights are fine")

    def check(self, facts):
        for ms in by_scope((m for m in facts.all_mentions() if m.highlighted), self.opts.scope, per_term=False):
            if len(ms) > self.opts.max:
                m = ms[self.opts.max]
                yield self.at(m, f"This {self.opts.scope} has {len(ms)} highlights (the limit is {self.opts.max}).",
                              ways=["remove highlights of terms the reader already knows",
                                    "or split the section"])
