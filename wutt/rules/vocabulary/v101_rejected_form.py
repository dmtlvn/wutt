from ...diagnostics import Edit
from .. import Rule, rule


@rule("V101", "rejected-form", "warn", fix="unsafe", since="0.9.0")
class RejectedForm(Rule):
    """Text matches a rejected form of a term.

    ## Why
    A rejected form is a wording the maintainers decided is wrong for the term, often a name an
    agent invented. The unsafe fix replaces it with the term's name. Check the result: the match
    may be a false alarm, and the grammar around it may need adjusting.

    ## Examples
    ```markdown fail
    Loads go through the IO queue.
    ```
    ```markdown pass
    Loads go through the DMA queue.
    ```
    """

    def check(self, facts):
        for pf in facts.pages.values():
            for h in pf.rejects:
                t = facts.terms[h.form.term]
                repl = t.canonical(h.plural)
                before = h.block.text[:h.start].rstrip()
                if h.surface[:1].isupper() and (not before or before.endswith((".", "!", "?", ":"))):
                    repl = repl[:1].upper() + repl[1:]
                s, e = h.block.source_span(h.start, h.end)
                edits = [Edit(s, e, repl)] if s >= 0 else []
                yield self.at_text(pf, h.block, h.start, h.end, f'Rejected form "{h.surface}". Use "{t.name}" '
                                   f"({t.id}).", term=t.id, edits=edits,
                                   ways=[f'replace it with "{repl}"'])
