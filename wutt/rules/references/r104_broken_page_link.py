from .. import Rule, rule


@rule("R104", "broken-page-link", "warn", since="0.9.0")
class BrokenPageLink(Rule):
    """A link points to a docs page that doesn't exist.

    ## Why
    Page links are part of how readers find definitions, and wutt follows them to check
    introductions. A broken one helps nobody.

    ## Examples
    ```markdown fail
    See [the memory page](memory.md).
    ```
    ```files pass
    --- docs/index.md ---
    See [the memory page](memory.md).
    --- docs/memory.md ---
    Memory.
    ```
    """

    def check(self, facts):
        for pf in facts.pages.values():
            for bi, link in pf.broken:
                block = pf.page.blocks[bi]
                yield self.at_text(pf, block, link.start, link.end, f"The link to '{link.target}' points to a page "
                                   "that doesn't exist.", ways=["correct the path, or create the page"])
