from ...diagnostics import plural
from ...forms import SIMPLIFY
from .. import Rule, rule


@rule("G104", "unsafe-regex", "error", since="0.9.0")
class UnsafeRegex(Rule):
    """A regex form doesn't compile, matches the empty string, or could take too much time or memory.

    ## Why
    A broken pattern silently matches nothing, an empty match matches everywhere, and a pattern
    that backtracks badly can stall every check. Patterns that time out are skipped. wutt doesn't
    use a pattern at all if its repeat counts, the numbers in braces, multiply as in `(?:a{99}){99}`,
    or if it calls itself or another part of itself, as with `(?R)`: a short one like that can use
    up the computer's memory.

    ## Examples
    ```files fail
    --- docs/glossary/dma_queue.yaml ---
    name: DMA queue
    summary: The instruction queue that holds data-movement instructions.
    reject:
      - regex: 'I/?O queues?('
    --- docs/index.md ---
    Nothing here.
    ```
    ```files fail
    --- docs/glossary/dma_queue.yaml ---
    name: DMA queue
    summary: The instruction queue that holds data-movement instructions.
    forms:
      - regex: '(DMA)?'
    --- docs/index.md ---
    Nothing here.
    ```
    ```files fail
    --- docs/glossary/dma_queue.yaml ---
    name: DMA queue
    summary: The instruction queue that holds data-movement instructions.
    reject:
      - regex: '(?:(?:I/?O ){99}){99}queues?'
    --- docs/index.md ---
    Nothing here.
    ```
    ```files pass
    --- docs/glossary/dma_queue.yaml ---
    name: DMA queue
    summary: The instruction queue that holds data-movement instructions.
    reject:
      - regex: 'I/?O queues?'
    --- docs/index.md ---
    Nothing here.
    ```
    """

    def check(self, facts):
        for t in facts.terms.values():
            for f in (*t.forms, *t.rejects):
                if f.error:
                    yield self.at_term(t, "reject" if f.reject else "forms", f"/{f.source}/: {f.error}.",
                                       line=f.line, ways=["fix the pattern, and add `examples` for it"])
        for matcher in (facts.glossary.forms, facts.glossary.rejects):
            places: dict = {}   # in which each pattern took too long
            for f, where in matcher.timeouts:
                places.setdefault(f, []).append(where)
            for f, found in places.items():
                t = facts.terms[f.term]
                more = f" and in {plural(len(found) - 1, 'more place')}" if len(found) > 1 else ""
                yield self.at_term(t, "reject" if f.reject else "forms", f"/{f.source}/ hit the time limit on "
                                   f"{found[0]}{more}, so it was skipped there.", line=f.line,
                                   ways=[SIMPLIFY])
