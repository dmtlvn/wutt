from .. import Rule, rule


@rule("G104", "unsafe-regex", "error", since="0.9.0")
class UnsafeRegex(Rule):
    """A regex form doesn't compile, matches the empty string, or hit the time limit.

    ## Why
    A broken pattern silently matches nothing, an empty match matches everywhere, and a pattern
    that backtracks badly can stall every check. Patterns that time out are skipped.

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
        seen = set()
        for matcher in (facts.glossary.forms, facts.glossary.rejects):
            for f, where in matcher.timeouts:
                if id(f) in seen:
                    continue
                seen.add(id(f))
                t = facts.terms[f.term]
                yield self.at_term(t, "reject" if f.reject else "forms", f"/{f.source}/ hit the time limit on "
                                   f"{where}, so it was skipped there.", line=f.line,
                                   ways=["simplify the pattern: avoid nested quantifiers such as (a+)+"])
