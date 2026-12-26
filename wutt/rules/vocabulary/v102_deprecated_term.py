from ...diagnostics import Edit
from ...parse import TAGGED
from .. import Rule, rule


@rule("V102", "deprecated-term", "warn", fix="unsafe", since="0.9.0")
class DeprecatedTerm(Rule):
    """A deprecated term is mentioned.

    ## Why
    The project has retired the term. The unsafe fix replaces plain wording with the replacement's
    name, and rewrites a link's text and ID.

    ## Examples
    ```markdown fail
    Arithmetic goes to the dataflow unit.
    ```
    ```markdown pass
    Arithmetic goes to the compute queue.
    ```
    """

    def check(self, facts):
        for m in facts.all_mentions():
            t = facts.terms[m.term]
            if not t.deprecated:
                continue
            new = facts.terms.get(t.replaced_by or "")
            edits, ways = [], ["rewrite the sentence without it"]
            if new is not None:
                ways = [f'use "{new.name}" ({new.id})']
                link, source = m.link, m.page.page.source
                if m.kind == "plain":
                    s, e = m.block.source_span(m.start, m.end)
                    if s >= 0:
                        edits = [Edit(s, e, new.name)]
                elif m.kind in TAGGED and link and link.id_start >= 0 and link.text_start >= 0:
                    old_id = source[link.id_start:link.id_end]
                    edits = [Edit(link.text_start, link.text_end, new.name),
                             Edit(link.id_start, link.id_end, old_id.replace(t.id, new.id))]
            yield self.at(m, f'"{m.surface}" ({t.id}) is deprecated.', edits=edits, ways=ways)
