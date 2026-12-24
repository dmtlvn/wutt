from collections import defaultdict
from typing import Literal

from .. import Rule, RuleOptions, rule, scope_key, unwrap_edit, wrap_edit


@rule("H102", "late-highlight", "off", fix="safe", since="0.9.0")
class LateHighlight(Rule):
    """A term's first highlight in a scope comes after a plain mention of it.

    ## Why
    The highlight is where a reader looks for help with a term, so it belongs on the first
    mention. The fix moves a term link to the first mention.

    ## Examples
    ```files fail
    --- docs/a.md ---
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    --- docs/b.md ---
    ---
    wutt:
      requires: [a.md]
    ---
    The tiler runs first. Later, the [tiler](term:tiler) runs again.
    ```
    ```files pass
    --- docs/a.md ---
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    --- docs/b.md ---
    ---
    wutt:
      requires: [a.md]
    ---
    The [tiler](term:tiler) runs first. Later, the tiler runs again.
    ```
    """

    class Options(RuleOptions):
        scope: Literal["page", "section"] = "page"

    def check(self, facts):
        groups: dict[tuple, list] = defaultdict(list)
        for m in facts.all_mentions():
            if not m.in_heading:
                groups[(*scope_key(m, self.opts.scope), m.term)].append(m)
        for ms in groups.values():
            highlight = next((m for m in ms if m.highlighted), None)
            if highlight is None or ms[0] is highlight:
                continue
            first = ms[0]
            edits = []
            if highlight.kind == "term":
                unwrap, wrap = unwrap_edit(highlight.page.page.source, highlight.link), wrap_edit(first)
                edits = [unwrap, wrap] if unwrap and wrap else []
            yield self.at(highlight, f"The first highlight of '{highlight.term}' comes after a plain mention at "
                          f"line {first.pos[0]}.", edits=edits,
                          ways=[f"move the highlight to the first mention: [{first.surface}](term:{first.term})"])
