from ...diagnostics import closest
from ...glossary import TERM_ID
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
            for site in pf.unknown_terms:
                link = site.link
                guess = closest(link.target, ids)
                ways = [f"did you mean '{guess}'?"] if guess else []
                if TERM_ID.fullmatch(link.target):   # an agent may run this as it is, so nothing else may be in it
                    ways.append(f"add the term: wutt term new {link.target} --name ... --summary ...")
                else:
                    ways.append("use the ID of a term, which has only lower-case letters, digits, '_', '.' and '-'")
                yield self.at_link(pf, site, f"Unknown term ID '{link.target}' in a "
                                   f"`{link.kind}:` link.", term=link.target, ways=ways)
