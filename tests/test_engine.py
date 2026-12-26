import json

import pytest
from conftest import LONG

from wutt.config import Settings
from wutt.engine import apply_fixes, run


def test_ignore_markers(repo):
    repo.write("docs/a.md", """
        <!-- wutt: ignore O101 -->
        The tiler runs.

        The tiler runs <!-- wutt: ignore "tiler" --> inline.

        <!-- wutt: ignore-start -->
        Loads use the IO queue.

        - and the IO queue
        <!-- wutt: ignore-end -->

        Not ignored: the IO queue.
        """)
    repo.write("docs/b.md", "---\nwutt:\n  ignore: [V101]\n---\nThe IO queue.\n")
    left = [(d.file, d.code, d.line) for d in repo.check() if d.code in ("O101", "V101", "I101")]
    assert left == [("docs/a.md", "V101", 12)]


def test_unused_marker_and_statistics(repo):
    repo.write("docs/a.md", "<!-- wutt: ignore V101 -->\nThe [tiler](term:tiler) runs.\n\nThe IO queue.\n")
    facts = repo.facts()
    result = run(facts, Settings.from_facts(facts))
    assert [(d.code, d.line) for d in result.diagnostics if d.code in ("I101", "V101")] == [("V101", 4), ("I101", 1)]
    assert ("V101", "rejected-form", 1, 0) in result.statistics()


MARKERS = """
    <!-- wutt: ignore -->
    The IO queue.

    <!-- wutt: ignore all -->
    The IO queue.

    <!-- wutt: ignore "IO queue" -->
    The IO queue.

    <!-- wutt: ignore O101 V101 -->
    The IO queue.

    <!-- wutt: ignore V101 -->
    The [tiler](term:tiler) runs.
    """


@pytest.mark.parametrize("args, stale", [
    ([], [13]), (["--select", "I101"], [13]), (["--select", "O101,I101"], [13]), (["--extend-select", "O110"], [13]),
    (["--ignore", "O101"], [13]),
    (["--ignore", "V101"], []),       # it was asked for that rule not to run, so nobody can tell
])
def test_a_marker_is_judged_by_every_rule_it_may_be_there_for(repo, args, stale):
    """`--select I101 --fix` deleted the markers that the rules it left out needed."""
    path = repo.write("docs/a.md", MARKERS)
    before = path.read_text(encoding="utf-8").splitlines()
    out = json.loads(repo.cli("check", *args, "-f", "json").output)["diagnostics"]
    assert [d["line"] for d in out if d["code"] == "I101"] == stale
    if args[:1] == ["--select"]:
        assert {d["code"] for d in out} <= set(args[1].split(","))
    repo.cli("check", *args, "--fix")
    assert path.read_text(encoding="utf-8").splitlines() == [
        line for n, line in enumerate(before, 1) if n not in stale]


def test_safe_and_unsafe_fixes(repo):
    repo.write("wutt.yaml", "version: 1\nrules:\n  H101: warn\n")
    repo.write("docs/a.md", f"The [tiler](def:tiler) splits tensors, {LONG}.\n")
    original = "---\nwutt:\n  requires: [a.md]\n---\nThe tiler and the IO queue.\n\nThe IO queues *stay*.\n"
    repo.write("docs/b.md", original)
    facts = repo.facts()
    settings = Settings.from_facts(facts)
    n, _ = apply_fixes(facts, settings, run(facts, settings), unsafe=False, write=True)
    assert n == 1 and repo.read("docs/b.md") == original.replace("The tiler", "The [tiler](term:tiler)")
    facts = repo.facts()
    n, _ = apply_fixes(facts, settings, run(facts, settings), unsafe=True, write=True)
    assert n == 2 and repo.read("docs/b.md").endswith("and the DMA queue.\n\nThe DMA queues *stay*.\n")


def test_unfixable(repo):
    repo.write("wutt.yaml", "version: 1\nfix:\n  unfixable: [V101]\n")
    repo.write("docs/a.md", "The IO queue.\n")
    facts = repo.facts()
    settings = Settings.from_facts(facts)
    assert apply_fixes(facts, settings, run(facts, settings), unsafe=True, write=False)[0] == 0


def test_html_fixes(repo):
    repo.write("wutt.yaml", "version: 1\nrules:\n  H103: warn\n")
    repo.write("docs/a.html", f"<p>The <dfn data-term=\"tiler\">tiler</dfn> splits, {LONG}. The "
                              "<a href=\"term:tiler\">tiler</a> runs, the <a href=\"term:tiler\">tiler</a> "
                              "runs again, then the IO queue.</p>\n")
    facts = repo.facts()
    settings = Settings.from_facts(facts)
    apply_fixes(facts, settings, run(facts, settings), unsafe=True, write=True)
    assert repo.read("docs/a.html").endswith('The <a href="term:tiler">tiler</a> runs, the tiler runs again, '
                                             "then the DMA queue.</p>\n")


def test_term_link_wraps_a_whole_code_span(repo):
    """Found by test_safe_fixes_keep_the_visible_text_and_converge: the link went inside the code span."""
    cases = {"docs/a.md": ("`kind` and `` kind `` and `dma.kind`.\n",
                           "[`kind`](term:dma_kind) and `` kind `` and `dma.kind`.\n"),
             "docs/b.html": ('<p><code class="x">kind</code></p>\n',
                             '<p><a href="term:dma_kind"><code class="x">kind</code></a></p>\n')}
    for rel, (text, _) in cases.items():
        repo.write(rel, text)
    facts = repo.facts()
    settings = Settings.from_facts(facts, select=["H101"])
    apply_fixes(facts, settings, run(facts, settings), unsafe=False, write=True)
    for rel, (_, fixed) in cases.items():
        assert repo.read(rel) == fixed


def test_term_link_skips_a_code_span_it_is_only_part_of(repo):
    repo.write("docs/a.md", "Use `kind x` here.\n")
    repo.write("docs/b.html", "<p>Use <code>kind x</code>.</p>\n")
    repo.write("docs/c.html", "<p>Use <CODE>kind</CODE>.</p>\n")
    facts = repo.facts()
    settings = Settings.from_facts(facts, select=["H101"])
    apply_fixes(facts, settings, run(facts, settings), unsafe=False, write=True)
    assert repo.read("docs/a.md") == "Use `kind x` here.\n"
    assert repo.read("docs/b.html") == "<p>Use <code>kind x</code>.</p>\n"
    assert repo.read("docs/c.html") == '<p>Use <a href="term:dma_kind"><CODE>kind</CODE></a>.</p>\n'


def _diag(*spans):
    from wutt.diagnostics import Diagnostic, Edit
    return Diagnostic("H101", "a.md", 1, 1, "m", edits=[Edit(s, e, r) for s, e, r in spans])


def test_apply_edits_skips_invalid_and_overlapping_edits_but_applies_the_rest():
    from wutt.engine import apply_edits
    source = "0123456789"
    diags = [_diag((-1, 2, "X")), _diag((8, 11, "X")), _diag((5, 3, "X")),      # invalid: skipped
             _diag((0, 2, "a")), _diag((1, 3, "b")),                             # overlaps the one before
             _diag((2, 4, "c")),                                                 # touches it: fine
             _diag((6, 6, "d")), _diag((6, 6, "e")),                             # two insertions at one point
             _diag((7, 8, "f"), (9, 10, "g"))]                                   # two edits, one fix
    assert apply_edits(source, diags) == ("ac45d6f8g", 4)
    assert apply_edits(source, [_diag((0, 4, "a")), _diag((5, 6, "b")), _diag((3, 5, "c"))]) == ("a4b6789", 2)


def test_fix_counts_and_diffs_cover_every_file(repo):
    repo.write("docs/a.md", "The IO queue.\n")
    repo.write("docs/b.md", "Another IO queue.\n")
    res = repo.cli("check", "--select", "V101", "--diff", "--unsafe-fixes")
    assert res.exit_code == 1 and "Would fix 2 problems." in res.output
    assert ("--- a/docs/a.md\n+++ b/docs/a.md\n@@ -1 +1 @@\n-The IO queue.\n+The DMA queue.\n"
            "--- a/docs/b.md\n+++ b/docs/b.md\n@@ -1 +1 @@\n-Another IO queue.\n+Another DMA queue.\n") in res.output
    assert "Fixed 2 problems." in repo.cli("check", "--select", "V101", "--fix", "--unsafe-fixes").output


def test_source_span():
    from wutt.parse.model import Block
    b = Block("abcd", [0, 1, -1, 3], 1, 1, 0)
    assert b.source_span(0, 2) == (0, 2) and b.source_span(0, 4) == (0, 4)
    assert b.source_span(2, 3) == (-1, -1) and b.source_span(1, 3) == (-1, -1) and b.source_span(2, 4) == (-1, -1)
