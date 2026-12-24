from ...glossary import variants
from .. import Rule, rule


@rule("G103", "ambiguous-form", "error", since="0.9.0")
class AmbiguousForm(Rule):
    """Two terms share a form, or one term's regex matches another term's form.

    ## Why
    A wording that belongs to two terms can't be resolved to either, so every mention of it is a
    coin toss.

    ## Examples
    ```files fail
    --- docs/glossary/tiler.yaml ---
    name: tiler
    summary: The compiler pass that splits tensors into tiles.
    forms: [splitter]
    --- docs/glossary/planner.yaml ---
    name: planner
    summary: The compiler pass that orders the tiles.
    forms: [splitter]
    --- docs/index.md ---
    Nothing here.
    ```
    ```files fail
    --- docs/glossary/tiler.yaml ---
    name: tiler
    summary: The compiler pass that splits tensors into tiles.
    forms:
      - regex: 'tile (splitter|planner)'
    --- docs/glossary/planner.yaml ---
    name: tile planner
    summary: The compiler pass that orders the tiles.
    --- docs/index.md ---
    Nothing here.
    ```
    ```markdown pass
    The example glossary has no shared forms.
    ```
    """

    def check(self, facts):
        owner: dict[str, str] = {}
        literals = []
        for t in facts.terms.values():
            for f in t.forms:
                if f.literal is None:
                    continue
                for v, _ in variants(f.literal, f.plural):
                    literals.append((t, v))
                    other = owner.setdefault(v.lower(), t.id)
                    if other != t.id:
                        yield self.at_term(t, "forms", f'"{v}" is a form of both \'{other}\' and \'{t.id}\'.',
                                           line=f.line, ways=["remove it from one entry", "or merge the two terms"])
        for t in facts.terms.values():
            for f in t.forms:
                if f.pattern is None or f.error:
                    continue
                for other, v in literals:
                    if other is not t and f.pattern.fullmatch(v, timeout=0.2):
                        yield self.at_term(t, "forms", f"The regex /{f.source}/ of '{t.id}' matches \"{v}\", "
                                           f"a form of '{other.id}'.", line=f.line,
                                           ways=["narrow the regex, and add the other form to `counterexamples`"])
