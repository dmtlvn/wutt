"""Hypothesis strategies: small doc sets over the example glossary, renderable as Markdown or HTML.

A document is a list of pages, a page a list of blocks, and a block a kind ("p", "h2" or "li") with
a list of inline items. Each block takes one line in both renderings, so line numbers agree.
"""

from __future__ import annotations

import re

from hypothesis import strategies as st

from wutt.examples import EXAMPLE_GLOSSARY

NAMES = {"dma_queue": "DMA queue", "compute_queue": "compute queue", "tiler": "tiler", "mem_bank": "memory bank",
         "mem_channel": "memory channel"}
FILLER = ["data", "moves", "through", "each", "cycle", "then", "waits", "fast", "the", "and", "loads", "tiles",
          "store", "IO queue", "dataflow unit", "bank", "channel"]
TERM_IDS = sorted(NAMES)


def inline(pages: int):
    term = st.sampled_from(TERM_IDS)
    return st.one_of(
        st.tuples(st.just("word"), st.sampled_from(FILLER), st.just("")),
        term.map(lambda t: ("plain", NAMES[t], "")),
        st.tuples(st.sampled_from(["def", "term", "fwd"]), term).map(lambda kt: (kt[0], NAMES[kt[1]], kt[1])),
        st.tuples(st.sampled_from(["term", "fwd"]), term).map(lambda kt: (kt[0], "it", kt[1])),  # not a form
        st.tuples(st.just("code"), st.sampled_from(["kind", "load", "dma_queue", "a`b", "x``y"]), st.just("")),
        st.tuples(st.just("em"), st.sampled_from(FILLER + list(NAMES.values())), st.just("")),
        st.tuples(st.just("page"), st.sampled_from(["the next page"] + list(NAMES.values())),
                  st.integers(0, pages - 1).map(str)),
    )


@st.composite
def docs(draw, max_pages: int = 3):
    n = draw(st.integers(1, max_pages))
    block = st.tuples(st.sampled_from(["p", "p", "p", "h2", "li"]), st.lists(inline(n), min_size=1, max_size=10))
    return [draw(st.lists(block, min_size=1, max_size=6)) for _ in range(n)]


def _md_inline(kind: str, text: str, target: str) -> str:
    if kind in ("word", "plain"):
        return text
    if kind == "code":  # a run of backticks one longer than any inside
        ticks = "`" * (max((len(r) for r in re.findall(r"`+", text)), default=0) + 1)
        return f"{ticks}{text}{ticks}"
    if kind == "em":
        return f"*{text}*"
    if kind == "page":
        return f"[{text}](p{target}.md)"
    return f"[{text}]({kind}:{target})"


def _html_inline(kind: str, text: str, target: str) -> str:
    if kind in ("word", "plain"):
        return text
    if kind == "code":
        return f"<code>{text}</code>"
    if kind == "em":
        return f"<em>{text}</em>"
    if kind == "page":
        return f'<a href="p{target}.html">{text}</a>'
    if kind == "def":
        return f'<dfn data-term="{target}">{text}</dfn>'
    return f'<a href="{kind}:{target}">{text}</a>'


def markdown(page) -> str:
    lines = []
    for kind, items in page:
        text = " ".join(_md_inline(*i) for i in items)
        lines.append({"p": text, "h2": f"## {text}", "li": f"- {text}"}[kind])
    return "\n\n".join(lines) + "\n"


def html(page) -> str:
    lines = []
    for kind, items in page:
        text = " ".join(_html_inline(*i) for i in items)
        lines.append({"p": f"<p>{text}</p>", "h2": f"<h2>{text}</h2>", "li": f"<ul><li>{text}</li></ul>"}[kind])
    return "\n\n".join(lines) + "\n"


def files(doc, fmt: str = "md", requires: dict[int, list[int]] | None = None) -> dict[str, str]:
    out = {f"docs/glossary/{k}.yaml": v for k, v in EXAMPLE_GLOSSARY.items()}
    for i, page in enumerate(doc):
        body = markdown(page) if fmt == "md" else html(page)
        reqs = (requires or {}).get(i)
        if reqs:
            body = f"---\nwutt:\n  requires: [{', '.join(f'p{j}.md' for j in reqs)}]\n---\n" + body
        out[f"docs/p{i}.{fmt}"] = body
    return out
