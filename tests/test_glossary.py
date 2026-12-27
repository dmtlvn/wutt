import json

from conftest import set_home

from wutt import files, words
from wutt.glossary import load_glossary


def glossary(tmp_path, **entries):
    folder = tmp_path / "docs/glossary"
    folder.mkdir(parents=True, exist_ok=True)
    for term_id, text in entries.items():
        (folder / f"{term_id}.yaml").write_text(text)
    return load_glossary(folder, tmp_path)


def forms(g, term_id):
    return {f.source: f for f in g.terms[term_id].forms}


def test_detect_auto(tmp_path):
    g = glossary(tmp_path,
                 tiler="name: tiler\nsummary: s\n",
                 bank="name: memory bank\nsummary: s\nforms: [bank, {text: lane, detect: always}]\n",
                 dma="name: DMA\nsummary: s\n",
                 kind="name: kind\nsummary: s\nforms: [{text: kind, code: only}]\n")
    assert forms(g, "tiler")["tiler"].detect                      # rare word
    assert forms(g, "bank")["memory bank"].detect                 # two words
    assert not forms(g, "bank")["bank"].detect                    # common word
    assert forms(g, "bank")["lane"].detect                        # explicit
    assert forms(g, "dma")["DMA"].detect and forms(g, "dma")["DMA"].exact
    kind = g.terms["kind"].forms
    assert not kind[0].detect and kind[1].detect                  # code-only forms are looked for


def test_rejects_default_to_detected_and_regex_boundaries(tmp_path):
    g = glossary(tmp_path, q="name: DMA queue\nsummary: s\nreject: [lane, {regex: 'I/?O queues?'}]\n")
    lane, rx = g.terms["q"].rejects
    assert lane.detect and rx.detect
    assert rx.matches("the IO queue") and rx.matches("I/O queues")
    assert not rx.matches("the IOMMU queue") and not rx.matches("RIO queue")


def test_schema_errors_have_locations(tmp_path):
    g = glossary(tmp_path, a="name: a\nsummary: s\nforms:\n  - {text: x, regex: y}\n", B="name: b\nsummary: s\n",
                 c="name: c\n")
    msgs = sorted((p.rel, p.line, p.message.split(":")[0]) for p in g.problems)
    assert msgs == [("docs/glossary/B.yaml", 1, "'B' is not a valid term ID"),
                    ("docs/glossary/a.yaml", 4, "forms.0"),
                    ("docs/glossary/c.yaml", 1, "summary")]


def test_regex_problems(tmp_path):
    g = glossary(tmp_path, a="name: a\nsummary: s\nforms: [{regex: '('}, {regex: 'x?'}]\n")
    errors = [f.error for f in g.terms["a"].forms[1:]]
    assert "doesn't compile" in errors[0] and "empty string" in errors[1]


def test_plurals_and_canonical(tmp_path):
    g = glossary(tmp_path, i="name: index\nsummary: s\n", q="name: DMA queue\nsummary: s\n")
    assert g.terms["i"].contains_form("indices") and g.terms["i"].contains_form("indexes")
    assert g.terms["q"].canonical(plural=True) == "DMA queues"


def test_lone_surrogate_is_reported(repo):
    """Found by test_any_glossary_entry_is_reported_not_crashed_on."""
    repo.write("docs/glossary/odd.yaml", 'name: odd\nsummary: "An odd \\ud800 entry."\n')
    assert "G101" in repo.codes()


def test_blank_forms_names_and_summaries_are_invalid(repo):
    """Found by test_term_commands: an empty form was accepted, and it made G107 fire too."""
    for text in ('name: thing\nsummary: A thing.\nforms: ["  "]\n', 'name: ""\nsummary: A thing.\n',
                 'name: thing\nsummary: " "\n', 'name: thing\nsummary: A thing.\nreject: [{text: ""}]\n'):
        repo.write("docs/glossary/thing.yaml", text)
        assert [c for c in repo.codes() if c.startswith("G")] == ["G101"], text


def test_regex_that_hits_the_time_limit_is_reported_once(repo):
    repo.write("wutt.yaml", "version: 1\nmatching:\n  regex-timeout-ms: 1\n")
    repo.write("docs/glossary/slow.yaml", "name: slow thing\nsummary: A pattern that backtracks badly.\n"
                                          "forms:\n  - {regex: '(x|xx)+y', detect: always, examples: [xxy]}\n")
    repo.write("docs/a.md", "x" * 40 + "\n\n" + "x" * 40 + "\n")
    found = [d for d in repo.check() if d.code == "G104"]
    assert len(found) == 1 and "hit the time limit on docs/a.md" in found[0].message


def test_word_cache_is_written_and_read_back(tmp_path, monkeypatch):
    def cold():  # what a new process starts with; mutmut's forked runs would otherwise inherit warm memos
        for name, value in (("_PLURALS", {}), ("_ZIPF", {}), ("_PLURALS_DIRTY", False), ("_ZIPF_DIRTY", False)):
            monkeypatch.setattr(words, name, value)
    cold()
    set_home(monkeypatch, tmp_path)
    glossary(tmp_path, t="name: tiler\nsummary: s\n")
    cache = files.home() / "words.json"
    data = json.loads(cache.read_text())
    assert "tilers" in data["plurals"]["tiler"] and data["zipf"]["tiler"] < 3
    cold()
    cached = data | {"plurals": {"tiler": ["tilerz"]}, "zipf": {"tiler": 7.0}}
    cache.write_text(json.dumps(cached))
    tiler = forms(glossary(tmp_path, t="name: tiler\nsummary: s\n"), "t")["tiler"]
    assert not tiler.detect and tiler.matches("two tilerz")   # the cached answers win
    assert not cache.read_text().count("tilers")              # nothing new to save, so the file is left alone
    cold()
    cache.write_text(json.dumps(cached | {"made_by": "wutt 0.9.0"}))   # another version may have answered differently
    assert forms(glossary(tmp_path, t="name: tiler\nsummary: s\n"), "t")["tiler"].detect
    cold()
    cache.write_text("{not json")
    assert forms(glossary(tmp_path, t="name: tiler\nsummary: s\n"), "t")["tiler"].detect
