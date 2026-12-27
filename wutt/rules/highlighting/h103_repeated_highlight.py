from pydantic import Field

from ...markup import unwrap_edit
from .. import Rule, RuleOptions, Scope, by_scope, rule


@rule("H103", "repeated-highlight", "off", fix="safe", since="0.9.0")
class RepeatedHighlight(Rule):
    """A term is highlighted more than `max` times in a scope.

    ## Why
    A page about one thing mentions it constantly, and linking every mention is noise that hides
    the links that matter. Only term links and forward mentions count. The definition site is the
    anchor the others point to, and a page link is also navigation, so neither is a repeat. The fix
    removes the extra term links.

    ## Examples
    ```markdown fail
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    The [tiler](term:tiler) runs first, and the [tiler](term:tiler) runs last.
    ```
    ```markdown pass
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    The tiler runs first, and the tiler runs last.
    ```
    ```markdown pass
    The [tiler](fwd:tiler) runs first. The [tiler](def:tiler) splits tensors into tiles that fit in memory.
    ```
    ```files pass
    --- docs/index.md ---
    The [tiler](term:tiler) runs first. See [the tiler page](tiler.md) for more.
    --- docs/tiler.md ---
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    ```
    """

    class Options(RuleOptions):
        scope: Scope = Field("page", description="where to count: each `page` or each `section`")
        max: int = Field(1, description="how many term links and forward mentions of one term are fine")

    def check(self, facts):
        for ms in by_scope((m for m in facts.all_mentions() if m.kind in ("term", "fwd")), self.opts.scope):
            for m in ms[self.opts.max:]:
                edit = unwrap_edit(m.page.page.source, m.link) if m.kind == "term" else None
                yield self.at(m, f"'{m.term}' is already highlighted {self.opts.max} "
                              f"{'time' if self.opts.max == 1 else 'times'} in this {self.opts.scope}.",
                              edits=[edit] if edit else [], ways=["remove the highlight"])
