from ...forms import SIMPLIFY
from ...words import variants
from .. import Rule, rule


@rule("G106", "reject-conflict", "error", since="0.9.0")
class RejectConflict(Rule):
    """A rejected form matches a form of some term.

    ## Why
    The rules could never be satisfied together: writing the term would produce a rejected
    wording.

    ## Examples
    ```files fail
    --- docs/glossary/dma_queue.yaml ---
    name: DMA queue
    summary: The instruction queue that holds data-movement instructions.
    reject:
      - regex: 'queues?'
    --- docs/index.md ---
    Nothing here.
    ```
    ```markdown pass
    The example glossary rejects "IO queue", which no term uses.
    ```
    """

    def check(self, facts):
        for t in facts.terms.values():
            for r in t.rejects:
                if r.error:
                    continue
                for other in facts.terms.values():
                    texts = [v for f in other.forms if f.literal for v, _ in variants(f.literal, f.plural)]
                    texts += [x for f in other.forms if f.pattern is not None for x in f.examples]
                    matches, hit = next(((m, x) for x in texts if (m := r.matches(x)) is not False), (False, ""))
                    if matches is None:
                        yield self.at_term(t, "reject", f'The rejected form "{r.source}" took too long on "{hit}", a '
                                           f"form of '{other.id}', so wutt can't tell whether it matches that.",
                                           line=r.line, ways=[SIMPLIFY])
                        break
                    if matches:
                        yield self.at_term(t, "reject", f'The rejected form "{r.source}" matches "{hit}", a form of '
                                           f"'{other.id}'.", line=r.line,
                                           ways=["narrow the rejected form", "or remove the form it matches"])
                        break
