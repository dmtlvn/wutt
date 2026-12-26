import posixpath

from pydantic import Field

from ...markup import address, page_link
from .. import Rule, RuleOptions, rule


@rule("O101", "undefined-term", "warn", since="0.9.0")
class UndefinedTerm(Rule):
    """A plain mention of a term that the reader has no way of knowing at that point.

    ## Why
    This is the central question wutt asks. At this point, the term isn't defined on this page or
    on a page this one requires, and no link or forward mention introduces it. A newcomer reading
    here doesn't know what it means.

    Only the first such mention of each term on a page is reported, with a count of the rest.

    ## Examples
    ```markdown fail
    The tiler splits tensors.
    ```
    ```markdown pass
    The [tiler](term:tiler) splits tensors. Later, the tiler runs again.
    ```
    ```files pass
    --- docs/a.md ---
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    --- docs/b.md ---
    ---
    wutt:
      requires: [a.md]
    ---
    The tiler runs first.
    ```
    ```files fail
    --- docs/a.md ---
    The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.
    --- docs/b.md ---
    The planner reads [the output](a.md). Then the tiler runs again.
    ```
    """

    class Options(RuleOptions):
        headings: bool = Field(False, description="also check mentions in headings")

    def check(self, facts):
        for pf in facts.pages.values():
            for m in pf.mentions:
                if m.kind != "plain" or m.known or (m.in_heading and not self.opts.headings):
                    continue
                if not facts.terms[m.term].deprecated:
                    d = self._report(facts, pf, m)
                    d.group, d.more = m.term, "mention"
                    yield d

    def _report(self, facts, pf, m):
        t = facts.terms[m.term]
        s, tid = m.surface, t.id
        sites = facts.definitions.get(tid, [])
        details = [f"Summary: {t.summary}"]
        for site in pf.page_links:
            before = (site.block_index, site.link.end) <= (m.block_index, m.start)
            if before and facts.depth(site.target, tid) is not None:
                line = pf.page.position(site.link.src_start)[0]
                details.append(f"The link at line {line} leads to the definition of '{tid}', but its text doesn't "
                               "name it. Name the term in the link text, or mark this mention.")
                break
        if not sites:
            ways = [f"define it here: {m.as_link('def')}, followed by an explanation",
                    f"or mark it {m.as_link('fwd')} if it is explained further down",
                    f"or link it: {m.as_link()}, which points at the glossary page until it is defined"]
        elif sites[0].page is pf:
            ways = [f"mark it {m.as_link('fwd')}: it is defined further down, at line {sites[0].pos[0]}",
                    "or move the definition before this point",
                    f"or link it: {m.as_link()}"]
        else:
            where = sites[0].page.doc_rel
            rel = posixpath.relpath(where, posixpath.dirname(pf.doc_rel) or ".")
            ways = [f"link it: {m.as_link()}, defined at {sites[0].where}",
                    f"or link to the page that defines it: {page_link(s, address(rel), m.block.html)}",
                    f"or add {where} to {pf.requires_setting}"]
        return self.at(m, f'"{s}" ({tid}) is not introduced at this point.', ways=ways, details=details)
