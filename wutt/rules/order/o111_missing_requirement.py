from collections import defaultdict

from pydantic import Field

from .. import Rule, RuleOptions, rule


@rule("O111", "missing-requirement", "off", status="preview", since="0.9.0")
class MissingRequirement(Rule):
    """A page introduces `min-terms` or more terms through links to the same page.

    ## Why
    A page that leans on another page's vocabulary probably assumes the reader has read it. Saying
    so with `requires` lets the page use those terms without a link each time. A page that comes
    later in the reading order is never suggested, because requiring it would make a cycle.

    ## Examples
    ```files fail
    --- docs/a.md ---
    The [tiler](def:tiler), the [compute queue](def:compute_queue) and the
    [DMA queue](def:dma_queue) are explained here together in one long paragraph.
    --- docs/b.md ---
    The [tiler](term:tiler) feeds the [compute queue](term:compute_queue) and the
    [DMA queue](term:dma_queue).
    ```
    ```files pass
    --- docs/a.md ---
    The [tiler](def:tiler), the [compute queue](def:compute_queue) and the
    [DMA queue](def:dma_queue) are explained here together in one long paragraph.
    --- docs/b.md ---
    ---
    wutt:
      requires: [a.md]
    ---
    The tiler feeds the compute queue and the DMA queue.
    ```
    ```files pass
    --- docs/a.md ---
    ---
    wutt:
      requires: [b.md]
    ---
    The [tiler](def:tiler), the [compute queue](def:compute_queue) and the
    [DMA queue](def:dma_queue) are explained here together in one long paragraph.
    --- docs/b.md ---
    The [tiler](term:tiler) feeds the [compute queue](term:compute_queue) and the
    [DMA queue](term:dma_queue).
    ```
    """

    class Options(RuleOptions):
        min_terms: int = Field(3, description="how many terms of the same page are too many without a requirement")

    def check(self, facts):
        for pf in facts.pages.values():
            ancestors = facts.ancestors(pf.doc_rel)
            later = facts.descendants(pf.doc_rel)  # requiring one of these would make a cycle
            buckets: dict[str, list] = defaultdict(list)
            for m in pf.mentions:
                sites = facts.definitions.get(m.term)
                if m.kind not in ("term", "link") or not sites:
                    continue
                home = sites[0].page.doc_rel
                if home == pf.doc_rel or home in ancestors or home in later:
                    continue
                if m.term not in {x.term for x in buckets[home]}:
                    buckets[home].append(m)
            for home, ms in buckets.items():
                if len(ms) >= self.opts.min_terms:
                    names = ", ".join(m.term for m in ms)
                    yield self.at(ms[0], f"This page introduces {len(ms)} terms through links to {home}: {names}.",
                                  ways=[f"add {home} to `requires`, and drop the links that only introduce"])
