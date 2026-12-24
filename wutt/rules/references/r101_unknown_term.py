from ...diagnostics import closest
from .. import Rule, rule


@rule("R101", "unknown-term", "error", since="0.9.0")
class UnknownTerm(Rule):
    """A `def:`, `term:` or `fwd:` link names a term ID that isn't in the glossary.

    ## Why
    The link points at nothing: there is no summary to show and no definition to go to.

    ## Examples
    ```markdown fail
    The [tiler](term:tiller) splits tensors.
    ```
    ```markdown pass
    The [tiler](term:tiler) splits tensors.
    ```
    """

    def check(self, facts):
        ids = list(facts.terms)
        for pf in facts.pages.values():
            for bi, link in pf.unknown:
                block = pf.page.blocks[bi]
                guess = closest(link.target, ids)
                ways = [f"did you mean '{guess}'?"] if guess else []
                ways.append(f"add the term: wutt term new {link.target} --name ... --summary ...")
                yield self.at_text(pf, block, link.start, link.end, f"Unknown term ID '{link.target}' in a "
                                   f"`{link.kind}:` link.", term=link.target, ways=ways)
