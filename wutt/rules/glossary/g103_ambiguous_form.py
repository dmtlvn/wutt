from ...forms import SHORT_TEXT_TIMEOUT
from ...words import variants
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
        wordings = [(t, f, v) for t in facts.terms.values() for f in t.forms if f.literal is not None
                    for v, _ in variants(f.literal, f.plural)]
        yield from self._shared_wordings(wordings)
        for t in facts.terms.values():
            for f in t.forms:
                if f.pattern is not None and not f.error:
                    yield from self._matches_of(t, f, [(other, v) for other, _, v in wordings if other is not t])

    def _shared_wordings(self, wordings):
        owner: dict[str, str] = {}
        for t, f, v in wordings:
            other = owner.setdefault(v.lower(), t.id)
            if other != t.id:
                yield self.at_term(t, "forms", f'"{v}" is a form of both \'{other}\' and \'{t.id}\'.',
                                   line=f.line, ways=["remove it from one entry", "or merge the two terms"])

    def _matches_of(self, t, regex, others):
        """Forms of other terms that this regex of `t` matches too."""
        for other, v in others:
            try:
                matches = regex.pattern.fullmatch(v, timeout=SHORT_TEXT_TIMEOUT)
            except TimeoutError:
                yield self.at_term(t, "forms", f"The regex /{regex.source}/ of '{t.id}' took too long on \"{v}\", "
                                   f"a form of '{other.id}', so wutt can't tell whether it matches that too.",
                                   line=regex.line, ways=["simplify the pattern: avoid nested quantifiers such as "
                                                          "(a+)+"])
                return   # one wait is enough: the pattern has to change anyway
            if matches:
                yield self.at_term(t, "forms", f"The regex /{regex.source}/ of '{t.id}' matches \"{v}\", "
                                   f"a form of '{other.id}'.", line=regex.line,
                                   ways=["narrow the regex, and add the other form to `counterexamples`"])
