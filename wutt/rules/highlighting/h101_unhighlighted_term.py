from pydantic import Field

from ...markup import wrap_edit
from .. import Rule, RuleOptions, Scope, by_scope, rule


@rule("H101", "unhighlighted-term", "off", fix="safe", since="0.9.0")
class UnhighlightedTerm(Rule):
    """A term is mentioned in a scope (a page or a section) but never highlighted there.

    ## Why
    Readers who arrive in the middle of a page look for the first marked mention of a term to find
    its definition. The fix turns the first mention into a term link.

    ## Examples
    ```files fail
    --- docs/a.md ---
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    --- docs/b.md ---
    ---
    wutt:
      requires: [a.md]
    ---
    The tiler runs first.
    ```
    ```files pass
    --- docs/a.md ---
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    --- docs/b.md ---
    ---
    wutt:
      requires: [a.md]
    ---
    The [tiler](term:tiler) runs first. The tiler runs again later.
    ```
    A highlight in a heading counts, although a heading mention is never required to be one:
    ```markdown pass
    ## The [tiler](term:tiler)

    The tiler runs first.
    ```
    """

    class Options(RuleOptions):
        scope: Scope = Field("page", description="where to count: each `page` or each `section`")
        inherited: bool = Field(
            True, description="also require highlights for terms the page inherits through `requires`")

    def check(self, facts):
        for ms in by_scope(facts.all_mentions(), self.opts.scope):
            body = [m for m in ms if not m.in_heading]
            if not body or any(m.highlighted for m in ms):  # H103 counts heading highlights too
                continue
            first = body[0]
            if not self.opts.inherited and any(j.kind == "inherited" for j in first.justifications):
                continue
            edit = wrap_edit(first)
            yield self.at(first, f"'{first.term}' is never highlighted in this {self.opts.scope}.",
                          edits=[edit] if edit else [], ways=[f"highlight it: {first.as_link()}"])
