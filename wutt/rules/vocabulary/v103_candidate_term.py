import re
from collections import defaultdict

from ...glossary import GAP
from .. import Rule, RuleOptions, rule

HEADS = ["queue", "unit", "engine", "buffer", "table", "pool", "pipeline", "stage", "controller", "scheduler",
         "allocator", "cache", "register", "bus", "pass", "model", "graph", "layout", "format", "mode"]
STOP = {"the", "a", "an", "this", "that", "each", "every", "same", "one", "two", "its", "our", "their", "of",
        "and", "or", "to", "in", "on", "for", "with", "by", "is", "are", "first", "second", "next", "other"}
ACRONYM = re.compile(r"(?<![\w-])([A-Z]{2,}[A-Z0-9]*)s?(?![\w-])")  # two capitals or more, so not G101
CUE = re.compile(r"\b(?:we call|called|referred to as|known as|termed)\s+(?:the\s+|an?\s+)?"
                 r"[\"'*_]*([A-Za-z0-9][\w/-]*(?: [\w/-]+){0,2})[\"'*_]*(?=[\s.,;:)]|$)")
TRAIL = STOP | {"because", "which", "who", "when", "where", "while", "since", "so", "but", "if", "as", "it", "was",
                "here", "there", "now", "then"}


@rule("V103", "candidate-term", "off", status="preview", since="0.9.0")
class CandidateTerm(Rule):
    """An unregistered phrase looks like a term.

    ## Why
    wutt only checks terms in the glossary, so a name an agent invents is invisible until someone
    registers it. This rule looks for likely terms: repeated acronyms, repeated phrases that end in
    a head noun such as "queue" or "unit", and naming cues such as "we call X".

    ## Examples
    ```markdown fail
    Tiles stream through the tile engine. The tile engine is fast.
    ```
    ```markdown pass
    Tiles stream through the DMA queue. The DMA queue is fast.
    ```
    ```markdown pass
    Rule G101 checks entries, and G101 runs first.
    ```
    """

    class Options(RuleOptions):
        min_count: int = 2       # repetitions needed for acronyms and head-noun phrases
        ignore: list[str] = []   # phrases that are not terms, e.g. CPU, GPU
        heads: list[str] = HEADS

    def check(self, facts):
        heads = "|".join(re.escape(h) for h in self.opts.heads)
        phrase = re.compile(rf"(?<![\w-])((?:[\w/]+[ -]){{1,2}}(?:{heads}))s?(?![\w-])", re.IGNORECASE)
        ignore = {x.lower() for x in self.opts.ignore}
        found: dict[str, list] = defaultdict(list)
        cues: dict[str, tuple] = {}
        for pf in facts.pages.values():
            for bi, block in enumerate(pf.page.blocks):
                chars = list(block.view(False))
                for m in [*pf.block_mentions(bi), *(h for h in pf.rejects if h.block_index == bi)]:
                    chars[m.start:m.end] = GAP * (m.end - m.start)  # already a known wording
                text = "".join(chars)
                for m in ACRONYM.finditer(text):
                    found[m.group(1)].append((pf, block, m.start(1), m.end(1)))
                for m in phrase.finditer(text):
                    words = m.group(1).split()
                    while words and words[0].lower() in STOP:
                        words.pop(0)
                    if len(words) >= 2:
                        key = " ".join(words).lower()
                        start = m.start(1) + m.group(1).lower().find(words[0].lower())
                        found[key].append((pf, block, start, m.end(1)))
                for m in CUE.finditer(text):
                    words = m.group(1).split(" ")
                    while len(words) > 1 and words[-1].lower() in TRAIL:
                        words.pop()
                    name = " ".join(words)
                    cues.setdefault(name.lower(), (pf, block, m.start(1), m.start(1) + len(name)))
        reported = set()
        for key, hits in sorted(found.items()):
            if len(hits) >= self.opts.min_count and key.lower() not in ignore:
                d = self._report(facts, key, hits)
                if d:
                    reported.add(key.lower())
                    yield d
        for key, hit in sorted(cues.items()):
            if key not in reported and key not in ignore:
                d = self._report(facts, key, [hit], cue=True)
                if d:
                    yield d

    def _report(self, facts, key, hits, cue=False):
        pf, block, s, e = hits[0]
        surface = block.text[s:e]
        if any(t.contains_form(surface) for t in facts.terms.values()):
            return None
        pages = len({h[0].rel for h in hits})
        why = "introduced with a naming cue" if cue else f"{len(hits)} mentions on {pages} " \
              f"{'page' if pages == 1 else 'pages'}"
        return self.at_text(pf, block, s, e, f'"{surface}" looks like a term ({why}), but it isn\'t in the glossary.',
                            ways=[f"add it: wutt term new ID --name \"{surface}\" --summary ...",
                                  "or add it to an existing term's forms or rejected forms",
                                  "or list it in this rule's `ignore` option"])
