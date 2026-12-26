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
            for site in pf.broken_links:
                yield self.at_link(pf, site, f"The link to '{site.link.target}' points to a page "
                                   "that doesn't exist.", ways=["correct the path, or create the page"])
