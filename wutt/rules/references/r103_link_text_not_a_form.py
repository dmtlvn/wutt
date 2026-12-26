from ...parse import TAGGED
from .. import Rule, rule


@rule("R103", "link-text-not-a-form", "warn", since="0.9.0")
class LinkTextNotAForm(Rule):
    """A term link's text contains none of the term's forms.

    ## Why
    Readers learn a term by its name. A link that says something else teaches a second name, and
    after a rename it shows that the old wording is still around.

    ## Examples
    ```markdown fail
    Tiles are split by the [splitter](term:tiler).
    ```
    ```markdown pass
    Tiles are split by the [tiler](term:tiler).
    ```
    """

    def check(self, facts):
        for m in facts.all_mentions():
            if m.kind in TAGGED and not facts.terms[m.term].contains_form(m.surface):
                t = facts.terms[m.term]
                yield self.at(m, f'Link text "{m.surface}" is not a form of \'{t.id}\' ("{t.name}").',
                              ways=[f"use a form as the link text, e.g. {m.as_link(m.kind, t.name)}",
                                    "or add this wording to the term's forms"])
