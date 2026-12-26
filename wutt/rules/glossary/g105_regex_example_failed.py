from ...forms import SIMPLIFY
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
                tests = [("example", x, f.matches(x)) for x in f.examples]
                tests += [("counterexample", x, f.matches(x)) for x in f.counterexamples]
                for kind, text, matches in tests:
                    if matches is None:
                        yield self.at_term(t, key, f'/{f.source}/ took too long on its {kind} "{text}", so wutt can\'t '
                                           "tell whether it matches.", line=f.line, ways=[SIMPLIFY])
                    elif kind == "example" and not matches:
                        yield self.at_term(t, key, f'/{f.source}/ doesn\'t match its example "{text}".', line=f.line,
                                           ways=["fix the pattern", "or remove the example if it was wrong"])
                    elif kind == "counterexample" and matches:
                        yield self.at_term(t, key, f'/{f.source}/ matches its counterexample "{text}".', line=f.line,
                                           ways=["narrow the pattern", "or remove the counterexample"])
