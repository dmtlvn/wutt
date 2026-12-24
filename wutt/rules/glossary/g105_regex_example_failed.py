from .. import Rule, rule


@rule("G105", "regex-example-failed", "error", since="0.9.0")
class RegexExampleFailed(Rule):
    """A regex form misses one of its `examples`, or matches one of its `counterexamples`.

    ## Why
    Examples are the tests of a pattern. A failing example means the pattern doesn't do what its
    author meant.

    ## Examples
    ```files fail
    --- docs/glossary/dma_queue.yaml ---
    name: DMA queue
    summary: The instruction queue that holds data-movement instructions.
    reject:
      - regex: 'IO queues?'
        examples: [IO queue, I/O queue]
    --- docs/index.md ---
    Nothing here.
    ```
    ```files pass
    --- docs/glossary/dma_queue.yaml ---
    name: DMA queue
    summary: The instruction queue that holds data-movement instructions.
    reject:
      - regex: 'I/?O queues?'
        examples: [IO queue, I/O queues]
        counterexamples: [IOMMU queue]
    --- docs/index.md ---
    Nothing here.
    ```
    """

    def check(self, facts):
        for t in facts.terms.values():
            for f in (*t.forms, *t.rejects):
                if f.pattern is None or f.error:
                    continue
                key = "reject" if f.reject else "forms"
                for ex in f.examples:
                    if not f.matches(ex):
                        yield self.at_term(t, key, f'/{f.source}/ doesn\'t match its example "{ex}".', line=f.line,
                                           ways=["fix the pattern", "or remove the example if it was wrong"])
                for cx in f.counterexamples:
                    if f.matches(cx):
                        yield self.at_term(t, key, f'/{f.source}/ matches its counterexample "{cx}".', line=f.line,
                                           ways=["narrow the pattern", "or remove the counterexample"])
