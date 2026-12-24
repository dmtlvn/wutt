from collections import defaultdict
from typing import Literal

from .. import Rule, RuleOptions, rule, scope_key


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
        scope: Literal["page", "section"] = "section"
        max: int = 10

    def check(self, facts):
        groups: dict[tuple, list] = defaultdict(list)
        for m in facts.all_mentions():
            if m.highlighted:
                groups[scope_key(m, self.opts.scope)].append(m)
        for ms in groups.values():
            if len(ms) > self.opts.max:
                m = ms[self.opts.max]
                yield self.at(m, f"This {self.opts.scope} has {len(ms)} highlights (the limit is {self.opts.max}).",
                              ways=["remove highlights of terms the reader already knows",
                                    "or split the section"])
