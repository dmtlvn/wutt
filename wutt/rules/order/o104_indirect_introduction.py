import posixpath

from pydantic import Field

from .. import Rule, RuleOptions, rule


@rule("O104", "indirect-introduction", "warn", since="0.9.0")
class IndirectIntroduction(Rule):
    """A page link names a term, but the definition is further than `max-depth` hops beyond the link's target.

    ## Why
    A link whose text names a term promises an explanation on the other end. If the target only
    links on to the definition, the reader has to hunt for it.

    ## Examples
    ```files fail
    --- docs/index.md ---
    The planner reads the [tiler output](a.md).
    --- docs/a.md ---
    See [the details](b.md).
    --- docs/b.md ---
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    ```
    ```files pass
    --- docs/index.md ---
    The planner reads the [tiler output](b.md).
    --- docs/a.md ---
    See [the details](b.md).
    --- docs/b.md ---
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    ```
    """

    class Options(RuleOptions):
        max_depth: int = Field(0, description="extra hops allowed beyond the link's target")

    def check(self, facts):
        for m in facts.all_mentions():
            if m.kind != "link" or m.depth <= self.opts.max_depth:
                continue
            ok = [j for j in m.justifications if not (j.kind == "linked" and j.depth > self.opts.max_depth)]
            if ok:
                continue
            site = facts.definitions[m.term][0]
            rel = posixpath.relpath(site.page.doc_rel, posixpath.dirname(m.page.doc_rel) or ".")
            yield self.at(m, f"This link names '{m.term}', but its definition is {m.depth} "
                          f"{'hop' if m.depth == 1 else 'hops'} beyond the link's target, at {site.where}.",
                          ways=[f"link to the defining page directly: {rel}",
                                f"or use a term link: {m.as_link()}"])
