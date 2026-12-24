"""Properties that hold for any doc set: parsing, fixes, Markdown/HTML parity, renames, and metamorphic
relations of the knowledge model. HYPOTHESIS_PROFILE=thorough runs many more examples."""

import json
import tempfile
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

from conftest import LONG, Repo
from hypothesis import assume, given
from hypothesis import strategies as st
from strategies import NAMES, TERM_IDS, docs, files, markdown

from wutt.config import Settings
from wutt.engine import apply_fixes, run
from wutt.examples import write_project
from wutt.glossary import GAP
from wutt.parse import parse_page

WORDS = ["alder", "birch", "cedar", "dogwood", "elm", "fir", "ginkgo"]


@contextmanager
def scratch(files_: dict[str, str]):
    with tempfile.TemporaryDirectory() as tmp:
        write_project(Path(tmp), files_)
        yield Repo(Path(tmp))


def settings_for(facts, select=("all",)):
    config = facts.config.model_copy(update={"preview": True})
    return Settings(config, facts.config_path, facts.config_lines, select=list(select))


def check(r: Repo, select=("all",)):
    facts = r.facts()
    return run(facts, settings_for(facts, select)).diagnostics


def visible(r: Repo) -> dict[str, list[str]]:
    out = {}
    for path in sorted((r.root / "docs").glob("p*.*")):
        out[path.name] = [" ".join(b.text.replace(GAP, " ").split()) for b in parse_page(path, path.name).blocks]
    return out


def dag_edges(n: int):
    """Requirement lists where page i may require only pages before it."""
    return st.fixed_dictionaries({i: st.lists(st.integers(0, i - 1), unique=True, max_size=i) if i else st.just([])
                                  for i in range(n)})


# -- reading order ------------------------------------------------------------------


@st.composite
def dags(draw):
    n = draw(st.integers(2, len(WORDS)))
    return n, {i: sorted(draw(st.sets(st.integers(0, i - 1), max_size=i))) if i else [] for i in range(n)}


def build(root: Path, n: int, edges: dict, drop: tuple | None = None) -> Repo:
    r = Repo(root)
    r.write("wutt.yaml", "version: 1\n")
    for i in range(n):
        r.write(f"docs/glossary/{WORDS[i]}.yaml", f"name: {WORDS[i]} widget\nsummary: A part of the example.\n")
        reqs = [f"p{j}.md" for j in edges[i] if (j, i) != drop]
        uses = "".join(f" It builds on the {WORDS[j]} widget." for j in edges[i])
        front = f"---\nwutt:\n  requires: [{', '.join(reqs)}]\n---\n" if reqs else ""
        r.write(f"docs/p{i}.md", f"{front}The [{WORDS[i]} widget](def:{WORDS[i]}) is a part, {LONG}.{uses}\n")
    return r


@given(dags())
def test_requires_order_passes_and_dropped_edge_fails(dag):
    """A definition order that follows `requires` passes; dropping an edge a page relies on yields exactly
    the expected undefined-term diagnostic."""
    n, edges = dag
    with tempfile.TemporaryDirectory() as tmp:
        r = build(Path(tmp), n, edges)
        assert [d.code for d in r.check() if d.code.startswith("O")] == []
    pairs = [(j, i) for i in edges for j in edges[i]]
    if not pairs:
        return
    j, i = pairs[0]
    with tempfile.TemporaryDirectory() as tmp:
        r = build(Path(tmp), n, edges, drop=(j, i))
        reachable = _ancestors(edges, i, drop=(j, i))
        if j in reachable:
            return  # still inherited through another path
        found = [(d.code, d.term, d.file) for d in r.check() if d.code.startswith("O")]
        assert found == [("O101", WORDS[j], f"docs/p{i}.md")]


def _ancestors(edges, i, drop):
    seen, stack = set(), [i]
    while stack:
        k = stack.pop()
        for j in edges[k]:
            if (j, k) != drop and j not in seen:
                seen.add(j)
                stack.append(j)
    return seen


@given(docs(), st.data())
def test_more_requires_never_add_undefined_terms(doc, data):
    assume(len(doc) > 1)
    edges = data.draw(dag_edges(len(doc)))
    i = data.draw(st.integers(1, len(doc) - 1))
    j = data.draw(st.integers(0, i - 1))
    assume(j not in edges[i])
    counts = []
    for reqs in (edges, {**edges, i: edges[i] + [j]}):
        with scratch(files(doc, "md", reqs)) as r:
            counts.append(Counter((d.term, d.file) for d in check(r, ["O101"])))
    assert counts[1] <= counts[0]


# -- parsing --------------------------------------------------------------------------


def _same_char(source_char: str, text_char: str) -> bool:
    return text_char == (" " if source_char.isspace() else source_char.translate(str.maketrans("’‘“”", "''\"\"")))


@given(docs(max_pages=1), st.sampled_from(["md", "html"]))
def test_parser_offsets_point_at_the_source(doc, fmt):
    with scratch(files(doc, fmt)) as r:
        page = parse_page(r.root / f"docs/p0.{fmt}", f"docs/p0.{fmt}")
        for b in page.blocks:
            assert len(b.offsets) == len(b.text) == len(b.tagged) == len(b.code)
            for ch, off in zip(b.text, b.offsets, strict=True):
                assert off < 0 or _same_char(page.source[off], ch)
            for link in b.links:
                assert page.source[link.src_start] in "[<"
                shown = " ".join(b.text[link.start:link.end].split())
                assert shown == " ".join(page.source[link.text_start:link.text_end].split())
                if link.kind != "href":
                    assert link.target in page.source[link.id_start:link.id_end]


WRAPPED = {"admonition": ("!!! note\n\n", 4, ""), "tab": ('=== "Tab"\n\n', 4, ""), "html": ("<div markdown>\n\n", 0, "</div>\n")}


@given(docs(max_pages=1), st.sampled_from(sorted(WRAPPED)))
def test_wrapped_text_gets_the_same_diagnostics(doc, how):
    before, indent, after = WRAPPED[how]
    plain = files(doc)
    wrapped = dict(plain)
    body = "".join(" " * indent + ln if ln.strip() else ln for ln in plain["docs/p0.md"].splitlines(True))
    wrapped["docs/p0.md"] = before + body + "\n" + after

    def found(texts, down, right):
        with scratch(texts) as r:
            return {(d.code, d.term, d.line, d.col) if d.file != "docs/p0.md" or d.line <= down
                    else (d.code, d.term, d.line - down, d.col - right) for d in check(r)}
    assert found(wrapped, 2, indent) == found(plain, 0, 0)


MARKUP = st.lists(st.sampled_from(
    list("[]()<>!`*_#-:=\"' \n\t&;") + ["def:", "term:", "fwd:", "dma_queue", "DMA queue", "IO queue", "kind",
                                        "<!-- wutt: ignore", " O101", ' "DMA queue"', "-->", "ignore-start",
                                        "ignore-end", '<a href="', "<dfn data-term=", "</a>", "</dfn>", "---\n",
                                        "wutt:\n  requires: [", "p0.md", "<p>", "</p>", "<h2>", "&amp;", "&lt;",
                                        "<code>", "</code>", '<meta name="wutt-requires" content="', "!!! note",
                                        '=== "Tab"', "\n    ", "<div markdown>\n", "</div>\n", "<details>\n"]),
    max_size=60).map("".join)


@given(st.one_of(MARKUP, st.text(st.characters(exclude_categories=("Cs",)), max_size=200)),
       st.sampled_from(["md", "html"]))
def test_any_text_is_parsed_and_checked(text, fmt):
    with scratch({f"docs/p0.{fmt}": text}) as r:
        check(r)
        page = parse_page(r.root / f"docs/p0.{fmt}", f"docs/p0.{fmt}")
        for b in page.blocks:
            assert all(-1 <= o < len(page.source) for o in b.offsets)


VALUES = st.recursive(
    st.none() | st.booleans() | st.integers(-3, 3) | st.text(max_size=12),
    lambda inner: st.lists(inner, max_size=3) | st.dictionaries(
        st.sampled_from(["text", "regex", "detect", "case", "plural", "code", "raw", "examples", "counterexamples",
                         "other"]), inner, max_size=4),
    max_leaves=10)


@given(st.dictionaries(st.sampled_from(["name", "summary", "forms", "reject", "deprecated", "other"]), VALUES,
                       max_size=6))
def test_any_glossary_entry_is_reported_not_crashed_on(entry):
    with scratch({"docs/glossary/odd_term.yaml": json.dumps(entry),
                  "docs/glossary/tiler.yaml": "name: tiler\nsummary: The pass that splits tensors.\n",
                  "docs/p0.md": "The [tiler](def:tiler) and the [odd one](term:odd_term) sit here.\n"}) as r:
        check(r)


# -- fixes ----------------------------------------------------------------------------


@given(docs(), st.data())
def test_safe_fixes_keep_the_visible_text_and_converge(doc, data):
    edges = data.draw(dag_edges(len(doc)))
    with scratch(files(doc, "md", edges)) as r:
        before = visible(r)
        seen = set()
        for _ in range(10):  # the rounds `wutt check --fix` allows
            state = tuple(p.read_text() for p in sorted((r.root / "docs").glob("p*.md")))
            assert state not in seen, "safe fixes oscillate"
            seen.add(state)
            facts = r.facts()
            settings = settings_for(facts)
            n, _ = apply_fixes(facts, settings, run(facts, settings), unsafe=False, write=True)
            assert visible(r) == before
            if not n:
                break
        else:
            raise AssertionError("safe fixes still had work to do after 10 rounds")


# -- parity and determinism -------------------------------------------------------


@given(docs())
def test_markdown_and_html_get_the_same_diagnostics(doc):
    found = {}
    for fmt in ("md", "html"):
        with scratch(files(doc, fmt)) as r:
            cold = check(r)
            assert [d.to_dict() for d in check(r)] == [d.to_dict() for d in cold]  # from the parse cache
            found[fmt] = sorted((d.code, d.term or "", d.file.rsplit(".", 1)[0], d.line) for d in cold)
    assert found["md"] == found["html"]


# -- edits that must change nothing, or only remove ---------------------------------


@given(docs(max_pages=2), st.sampled_from(TERM_IDS), st.sampled_from(["md", "html"]))
def test_rename_and_back_restores_every_file(doc, term, fmt):
    with scratch(files(doc, fmt)) as r:
        def snapshot():
            return {p.relative_to(r.root): p.read_bytes() for p in r.root.rglob("*")
                    if p.is_file() and ".wutt" not in p.parts}
        before = snapshot()
        assert r.cli("term", "rename", term, "renamed").exit_code == 0
        pages = "".join(p.read_text() for p in (r.root / "docs").glob("p*.*"))
        assert f":{term}" not in pages and f'"{term}"' not in pages
        assert r.cli("term", "rename", "renamed", term).exit_code == 0
        assert snapshot() == before


@given(docs(max_pages=2), st.data())
def test_ignore_markers_only_remove_diagnostics(doc, data):
    page = data.draw(st.integers(0, len(doc) - 1))
    block = data.draw(st.integers(0, len(doc[page]) - 1))
    counts = []
    for marked in (False, True):
        fs = files(doc, "md")
        if marked:
            lines = markdown(doc[page]).split("\n\n")
            lines[block] += " <!-- wutt: ignore -->"
            fs[f"docs/p{page}.md"] = "\n\n".join(lines)
        with scratch(fs) as r:
            counts.append(Counter((d.code, d.term) for d in check(r) if not d.code.startswith("I")))
    assert counts[1] <= counts[0]


def test_strategies_cover_every_term():
    assert set(NAMES) == set(TERM_IDS)
