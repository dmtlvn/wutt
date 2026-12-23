from conftest import LONG


def mentions(repo, page):
    return repo.facts().pages[page].mentions


def kinds(m):
    return sorted((j.kind, j.depth, j.distance, j.scope) for j in m.justifications)


def test_justification_kinds(repo):
    repo.write("docs/a.md", f"The [tiler](def:tiler) splits tensors, {LONG}.\n")
    repo.write("docs/b.md", f"""
        ---
        wutt:
          requires: [a.md]
        ---
        The tiler runs. The [compute queue](fwd:compute_queue) comes later; the compute queue is fast.

        The [DMA queue](term:dma_queue) moves data. Then the DMA queue waits, and the compute queue too.

        The [compute queue](def:compute_queue) holds arithmetic instructions, {LONG}.
        """)
    ms = {(m.term, m.kind, m.block_index): m for m in mentions(repo, "b.md")}
    assert kinds(ms[("tiler", "plain", 0)]) == [("inherited", 0, 1, "")]
    assert kinds(ms[("compute_queue", "plain", 0)]) == [("announced", 0, 0, "block")]
    assert kinds(ms[("dma_queue", "plain", 1)]) == [("linked", 0, 0, "")]
    assert kinds(ms[("compute_queue", "plain", 1)]) == [("announced", 0, 0, "section")]
    fwd = ms[("compute_queue", "fwd", 0)]
    assert (fwd.resolution.kind, fwd.resolution.site.block_index) == ("section", 2)


def test_page_links_introduce_named_terms_with_depth(repo):
    repo.write("docs/a.md", "See [the details](b.md).\n")
    repo.write("docs/b.md", f"The [tiler](def:tiler) splits tensors, {LONG}.\n")
    repo.write("docs/c.md", "Read the [tiler output](a.md) and the [details](b.md). The tiler runs.\n")
    ms = mentions(repo, "c.md")
    link = next(m for m in ms if m.kind == "link")
    assert (link.term, link.depth, link.surface) == ("tiler", 1, "tiler")
    plain = next(m for m in ms if m.kind == "plain")
    assert kinds(plain) == [("linked", 1, 0, "")]  # the unnamed link to b.md introduces nothing


def test_term_style_highlight_means_term_links_dont_introduce(repo):
    repo.write("wutt.yaml", "version: 2\nterm-style: highlight\n")
    repo.write("docs/a.md", "The [tiler](term:tiler) runs. The tiler runs again.\n")
    plain = next(m for m in mentions(repo, "a.md") if m.kind == "plain")
    assert plain.justifications == []


def test_definition_group(repo):
    repo.write("docs/a.md", "A [memory channel](def:mem_channel) holds [memory banks](def:mem_bank), each a "
                            "memory channel slice.\n")
    ms = mentions(repo, "a.md")
    plain = next(m for m in ms if m.kind == "plain")
    assert kinds(plain) == [("defined", 0, 0, "")]


def test_spine_and_forward_resolution(repo):
    repo.write("docs/a.md", "The [tiler](fwd:tiler) is explained on the next page.\n")
    repo.write("docs/b.md", f"---\nwutt:\n  requires: [a.md]\n---\nThe [tiler](def:tiler) splits, {LONG}.\n")
    repo.write("docs/c.md", "The [tiler](fwd:tiler) is on an unrelated page.\n")
    facts = repo.facts()
    assert list(facts.spine.edges) == [("a.md", "b.md")]
    assert facts.pages["a.md"].mentions[0].resolution.kind == "descendant"
    assert facts.pages["c.md"].mentions[0].resolution.kind == "elsewhere"


def test_code_only_forms_match_inline_code(repo):
    repo.write("docs/a.md", "Set the `kind` field. Any kind of value.\n")
    ms = [m for m in mentions(repo, "a.md") if m.term == "dma_kind"]
    assert [(m.kind, m.surface) for m in ms] == [("plain", "kind")]


def test_known_at_stops_at_the_line_and_names_inherited_terms(repo):
    repo.write("docs/a.md", "The [tiler](def:tiler) splits tensors into tiles that fit in on-chip memory.\n")
    repo.write("docs/b.md", "---\nwutt:\n  requires: [a.md]\n---\nFirst line.\n\n"
                            "The [DMA queue](def:dma_queue) holds load and store instructions in issue order.\n")
    facts = repo.facts()
    pf = facts.pages["b.md"]
    early, late = facts.known_at(pf, 7), facts.known_at(pf, 8)
    assert set(early) == {"tiler"} and set(late) == {"tiler", "dma_queue"}
    assert early["tiler"] == ["inherited from a.md"]
    assert late["dma_queue"] == ["defined at line 7"]


def test_scope_describes_every_kind_of_justification(repo):
    repo.write("docs/a.md", f"The [tiler](def:tiler) {LONG}.\n")
    repo.write("docs/b.md", "---\nwutt:\n  requires: [a.md]\n---\nB.\n")
    repo.write("docs/h.md", f"The [DMA queue](def:dma_queue) {LONG}.\n\n"
                            f"The [compute queue](def:compute_queue) {LONG}.\n")
    repo.write("docs/p.md", "See [the queues](h.md).\n")
    repo.write("docs/c.md", "---\nwutt:\n  requires: [b.md]\n---\nThe [DMA queue](term:dma_queue) first.\n\n"
                            "The [compute queue](p.md) next.\n\n"
                            f"The [memory bank](fwd:mem_bank) and then the [memory bank](def:mem_bank) {LONG}.\n")
    facts = repo.facts()
    assert dict(facts.known_at(facts.pages["c.md"], 10 ** 9)) == {
        "tiler": ["inherited from a.md (2 steps away)"],
        "dma_queue": ["term link at line 5"],
        "compute_queue": ["page link at line 7, 1 hop from the definition"],
        "mem_bank": ["forward mention at line 9 (same page)", "defined at line 9"]}
    assert dict(facts.known_at(facts.pages["b.md"], 10 ** 9)) == {"tiler": ["inherited from a.md"]}
