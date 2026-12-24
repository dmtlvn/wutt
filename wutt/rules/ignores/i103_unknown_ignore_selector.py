from ...diagnostics import closest
from .. import BY_NAME, REGISTRY, Rule, resolve, rule


@rule("I103", "unknown-ignore-selector", "warn", since="0.9.0")
class UnknownIgnoreSelector(Rule):
    """An ignore marker, or a page's `ignore` list, names something that is not a rule.

    ## Why
    A misspelt selector ignores nothing, so the marker silently does nothing. I101 doesn't judge a
    marker like that: the fix is to correct the name, not to delete the marker.

    ## Examples
    ```markdown fail
    <!-- wutt: ignore V10 -->
    Loads go through the IO queue.
    ```
    ```markdown pass
    <!-- wutt: ignore V101 -->
    Loads go through the IO queue.
    ```
    ```files fail
    --- docs/index.md ---
    ---
    wutt:
      ignore: [undefined-terms]
    ---
    The tiler splits tensors.
    ```
    """

    post = True  # a marker can't silence the report that it is broken

    def check(self, facts):
        known = sorted({*REGISTRY, *BY_NAME, *(r.category() for r in REGISTRY.values()), "all"})
        for pf in facts.pages.values():
            page = pf.page
            found = [(m.line, s, "marker", page.source[m.src_start:m.src_end])
                     for m in page.markers if m.directive != "ignore-end" for s in m.selectors]
            found += [(page.ignore_line, s, "page", s) for s in page.ignore]
            for line, sel, what, context in found:
                if resolve(sel):
                    continue
                close = closest(sel, known)
                ways = [f"did you mean {close}?" if close else "`wutt rule --all` lists the rules"]
                if what == "marker":
                    ways.append('to ignore a phrase, quote it: "IO queue"')
                ignores = "this marker ignores" if what == "marker" else "the page ignores"
                yield self.at_line(pf.rel, line, f"'{sel}' is not a rule, rule name, category or 'all', so {ignores} "
                                   "nothing for it.", ways=ways, context=context)
