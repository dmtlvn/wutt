from .. import Rule, rule


@rule("D103", "missing-definition", "warn", since="0.9.0")
class MissingDefinition(Rule):
    """A term is mentioned but has no definition site anywhere.

    ## Why
    Readers only get the glossary summary, and term links point at the generated glossary page
    instead of an explanation.

    ## Examples
    ```markdown fail
    The [tiler](term:tiler) splits tensors.
    ```
    ```markdown pass
    The [tiler](def:tiler) is the compiler pass that splits each tensor into tiles that fit in memory.
    ```
    """

    def check(self, facts):
        seen = set()
        for m in facts.all_mentions():
            if m.term not in facts.definitions and m.term not in seen and not facts.terms[m.term].deprecated:
                seen.add(m.term)
                yield self.at(m, f"'{m.term}' has no definition site anywhere in the docs.",
                              ways=[f"define it where it belongs: [{m.surface}](def:{m.term}), followed by an "
                                    "explanation"])
