import html
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import unquote

import markdown
import pytest
from conftest import LONG, Repo
from markdown_it import MarkdownIt

from wutt import hooks
from wutt.agents import CLAUDE

NPU = Path(__file__).parent / "fixtures" / "npu"


def npu(tmp_path) -> Repo:
    shutil.copytree(NPU, tmp_path / "npu")
    return Repo(tmp_path / "npu")


def test_check_formats_and_exit_codes(tmp_path):
    r = npu(tmp_path)
    res = r.cli("check")
    assert res.exit_code == 0 and "V101 rejected-form" in res.output and "0 errors, 8 warnings" in res.output
    data = json.loads(r.cli("check", "-f", "json").output)
    assert {d["code"] for d in data["diagnostics"]} == {"O101", "V101", "D103"}
    assert r.cli("check", "--select", "V101", "-f", "agent").output.count("V101") == 2
    r.write("wutt.yaml", "version: 1\nrules:\n  V101: error\n")
    assert r.cli("check").exit_code == 1 and r.cli("check", "--exit-zero").exit_code == 0
    assert r.cli("check", "docs/compiler").exit_code == 0
    assert "V101" in r.cli("check", "--statistics").output


def test_fix_and_diff(tmp_path):
    r = npu(tmp_path)
    res = r.cli("check", "--select", "V101", "--diff", "--unsafe-fixes")
    assert res.exit_code == 1 and "+Tiles are loaded through the DMA queue" in res.output
    assert "IO queue" in r.read("docs/hw/memory.md")
    r.cli("check", "--select", "V101", "--fix")  # safe fixes only: V101's fix is unsafe
    assert "IO queue" in r.read("docs/hw/memory.md")
    r.cli("check", "--select", "V101", "--fix", "--unsafe-fixes")
    assert "IO queue" not in r.read("docs/hw/memory.md")


def test_rule_and_config_commands(tmp_path):
    r = npu(tmp_path)
    out = r.cli("rule", "O108").output
    assert "forward-off-page" in out and "allow-descendants" in out and "In this project: warn (default)" in out
    assert "O101" in r.cli("rule", "--all").output
    md = r.cli("rule", "--all", "--format", "md").output
    assert md.startswith("# Rules") and "### O108 forward-off-page" in md and "Reported:" in md
    r.write("wutt.yaml", "version: 1\nper-file-rules:\n  'compiler/**': {O: off}\n")
    shown = r.cli("config", "show", "docs/compiler/tiler.md").output
    assert "O101   undefined-term                 off" in shown
    assert json.loads(r.cli("config", "schema").output)["$defs"]["O108"]["description"].startswith("A forward mention")


def test_scope_ignores_spine(tmp_path):
    r = npu(tmp_path)
    out = r.cli("scope", "docs/hw/execution.html").output
    assert "requires: hw/memory.md" in out and "compute queue (compute_queue): defined at line" in out
    r.write("docs/hw/extra.md", '<!-- wutt: ignore O101 "bank" -- the vendor term -->\nThe bank.\n')
    out = r.cli("ignores").output
    assert 'ignore O101 "bank"  -- the vendor term' in out and "covers: The bank." in out
    assert r.cli("spine").output.splitlines()[:3] == ["compiler/tiler.md", "hw/extra.md", "index.md"]
    assert "p4 --> p3" in r.cli("spine", "--format", "mermaid").output


def test_scope_leaves_out_an_empty_list(tmp_path):
    repo = Repo(tmp_path)
    repo.write("wutt.yaml", "version: 1\n")
    repo.write("docs/glossary/tiler.yaml", "name: tiler\nsummary: The pass that splits tensors.\n")
    repo.write("docs/a.md", "# A\n\nHere is the [tiler](def:tiler).\n")
    known, unknown = "Known here:", "Not known yet"
    start, end = (repo.cli("scope", target).output for target in ("docs/a.md:1", "docs/a.md"))
    assert unknown in start and known not in start
    assert known in end and unknown not in end


def test_term_commands(tmp_path):
    r = npu(tmp_path)
    assert r.cli("term", "new", "tiler", "--name", "tiler", "--summary", "The pass that splits tensors.").exit_code == 0
    assert r.cli("term", "new", "tiler", "--name", "x", "--summary", "y").exit_code == 2
    assert "defined at: docs/hw/execution.html" in r.cli("term", "show", "DMA queues").output
    assert r.cli("term", "rename", "mem_bank", "bank").exit_code == 0
    assert 'href="term:bank"' in r.read("docs/hw/execution.html")
    assert (r.root / "docs/glossary/bank.yaml").is_file()
    r.cli("term", "deprecate", "compute_queue", "--by", "dma_queue")
    assert "deprecated: dma_queue" in r.read("docs/glossary/compute_queue.yaml")


def test_render_markdown_and_html(repo):
    repo.write("docs/a.md", f"The [tiler](def:tiler) splits, {LONG}. Not `[x](term:tiler)`.\n")
    repo.write("docs/sub/b.md", "The [tiler](term:tiler) again.\n")
    repo.write("docs/c.html", '<p>The <a href="term:tiler">tiler</a> and <dfn data-term="dma_queue">DMA queue'
                              '</dfn>.</p>\n')
    assert repo.cli("render", "--out", "out").exit_code == 0
    out = repo.root / "out"
    assert (out / "a.md").read_text().startswith('The <dfn id="term-tiler" title="The compiler pass that splits '
                                                 'tensors into tiles.">tiler</dfn>')
    assert "`[x](term:tiler)`" in (out / "a.md").read_text()
    assert (out / "sub/b.md").read_text() == ('The [tiler](../a.md#term-tiler "The compiler pass that splits tensors '
                                              'into tiles.") again.\n')
    assert '<a href="a.md#term-tiler" title=' in (out / "c.html").read_text()
    assert '<dfn id="term-dma_queue"' in (out / "c.html").read_text()
    assert '<a id="term-tiler"></a>' in (out / "glossary.md").read_text()


def test_render_shows_a_glossary_entry_as_it_is_written(repo):
    """Issue 29: Markdown took List<Tile> for an HTML tag, and the asterisks for emphasis."""
    name, summary = "Map<K, V>", "A List<Tile> & a[0](x) from foo_* or bar_*, `Set<T>` \\_ &lt; __init__ in snake_case."
    repo.write("docs/glossary/odd.yaml", f"name: '{name}'\nsummary: '{summary}'\n")
    repo.write("docs/glossary/old.yaml", "name: old map\nsummary: Gone.\ndeprecated: odd\n")
    repo.write("docs/a.md", "Nothing here.\n")
    assert repo.cli("render", "--out", "out").exit_code == 0
    text = (repo.root / "out/glossary.md").read_text()
    assert "in snake_case." in text                                       # nothing escaped without a need
    for page in (MarkdownIt().render(text), markdown.markdown(text)):     # CommonMark, and what MkDocs uses
        shown = html.unescape(re.sub(r"<[^>]+>", "", page))
        assert f"{name}: {summary.replace('`', '')}" in shown
        assert "<code>Set&lt;T&gt;</code>" in page and f"Use {name} instead." in shown


@pytest.mark.parametrize("suffix", ["md", "html"])
def test_render_links_to_pages_with_unusual_names(repo, suffix):
    """A space in the name ended the address of the link, so it wasn't a link any more."""
    name = f"50% (new) page #1 é.{suffix}"
    links = {"md": ("[tiler](def:tiler)", "[tiler](term:tiler)"),
             "html": ('<dfn data-term="tiler">tiler</dfn>', '<a href="term:tiler">tiler</a>')}[suffix]
    repo.write(f"docs/a b/{name}", f"<p>The {links[0]} is a pass.</p>\n" if suffix == "html" else links[0])
    repo.write(f"docs/index.{suffix}", f"<p>The {links[1]}.</p>\n" if suffix == "html" else links[1])
    assert repo.cli("render", "--out", "out").exit_code == 0
    for page in (f"out/index.{suffix}", f"out/glossary.{suffix}"):
        text = repo.read(page) if suffix == "html" else MarkdownIt().render(repo.read(page))
        found = [unquote(path) for path in re.findall(r'href="([^"#]+)#term-tiler"', text)]
        assert found == [f"a b/{name}"], page


def test_render_links_in_admonitions_and_html_blocks(repo):
    repo.write("docs/a.md", "!!! note\n    The [tiler](term:tiler).\n\n"
                            '<p>The <a href="term:tiler">tiler</a>.</p>\n\n<b markdown>x</b>\n')
    assert repo.cli("render", "--out", "out").exit_code == 0
    title = "The compiler pass that splits tensors into tiles."
    assert (repo.root / "out/a.md").read_text() == (
        f'!!! note\n    The [tiler](glossary.md#term-tiler "{title}").\n\n'
        f'<p>The <a href="glossary.md#term-tiler" title="{title}">tiler</a>.</p>\n\n<b markdown>x</b>\n')


def test_export(tmp_path):
    r = npu(tmp_path)
    data = json.loads(r.cli("export", "json").output)
    assert data["spine"] == [["hw/execution.html", "hw/memory.md"], ["hw/memory.md", "index.md"]]
    assert r.cli("export", "json", "--out", "terms.json").exit_code == 0
    assert json.loads((r.root / "terms.json").read_text()) == data
    refused = r.cli("export", "vale")
    assert refused.exit_code == 2 and "'vale' is not one of json" in refused.output


def hook(r, event, **data):
    data.setdefault("cwd", str(r.root))
    return hooks.answer(CLAUDE, event, json.dumps(data))


def test_hooks(tmp_path, capsys):
    r = npu(tmp_path)
    page = str(r.root / "docs/hw/memory.md")
    assert hook(r, "post-edit", tool_input={"file_path": page}) == 2
    assert "V101" in capsys.readouterr().err
    assert hook(r, "post-edit", tool_input={"file_path": page}) == 0      # the same warnings aren't repeated
    assert hook(r, "post-edit", tool_input={"file_path": str(r.root / "README.md")}) == 0
    assert hook(r, "stop") == 0                                          # warnings never block
    r.write("wutt.yaml", "version: 1\nrules:\n  V101: error\n")
    assert hook(r, "stop", stop_hook_active=False) == 2
    assert hook(r, "stop", stop_hook_active=True) == 0                   # unchanged: let the agent stop


def test_init(tmp_path):
    r = Repo(tmp_path)
    assert r.cli("init", "--agent", "claude").exit_code == 0
    settings = json.loads(r.read(".claude/settings.json"))
    assert set(settings["hooks"]) == {"PostToolUse", "PostToolUseFailure", "Stop"}
    assert r.cli("check").exit_code == 0


@pytest.mark.parametrize("command", ["tools/venv/Scripts/wutt.EXE", "tools/venv/bin/wutt", "C:/a/wutt.exe"])
@pytest.mark.parametrize("agent", ["claude", "codex", "antigravity"])
def test_init_finds_its_own_hooks_again(repo, agent, command):
    """It didn't on Windows, where a program ends in .exe, so each run added all the hooks once more."""
    paths = {"claude": ".claude/settings.json", "codex": ".codex/hooks.json", "antigravity": ".agents/hooks.json"}
    texts = []
    for _ in range(2):
        assert repo.cli("init", "--agent", agent, "--command", command).exit_code == 0
        texts.append(repo.read(paths[agent]))
    assert texts[0] == texts[1] and texts[0].count("--event stop") == 1


def test_a_hook_for_an_agent_that_wutt_does_not_know_holds_nobody(repo):
    """Exit code 2 would tell the agent to go on, at every stop."""
    res = repo.cli("hook", "claud", "--event", "stop", stdin="{}")
    assert res.exit_code == 1 and "'claud' is not one of claude, codex, antigravity" in res.output


def test_fix_repeats_until_nothing_is_left(repo):
    """Found by test_safe_fixes_keep_the_visible_text_and_converge: each fix here enables the next."""
    repo.write("wutt.yaml", "version: 1\npreview: true\nrules:\n  all: warn\n")
    repo.write("docs/p0.md", "memory bank\n\n## [it](fwd:mem_bank)\n\n[memory bank](fwd:mem_bank)\n")
    res = repo.cli("check", "--fix")
    assert "Fixed 4 problems." in res.output
    assert repo.read("docs/p0.md") == "[memory bank](term:mem_bank)\n\n## it\n\nmemory bank\n"
    assert "Would fix 0 problems." in repo.cli("check", "--diff").output


def test_rule_command(repo, tmp_path):
    assert "Default: warn" in repo.cli("rule", "O101").output
    assert repo.cli("rule", "undefined-term").output == repo.cli("rule", "o101").output
    assert "O101  undefined-term" in repo.cli("rule", "--all").output
    assert repo.cli("rule", "--all", "--format", "md").output.startswith("# Rules")
    res = repo.cli("rule", "H101", "--test")
    assert res.exit_code == 0 and "H101 unhighlighted-term: 3 examples ok" in res.output
    for args in (["rule"], ["rule", "X999"], ["rule", "X999", "--test"]):
        assert repo.cli(*args).exit_code == 2
    (tmp_path / "elsewhere").mkdir()
    assert "O101" in Repo(tmp_path / "elsewhere").cli("rule", "O101").output  # works without a project


def test_rule_test_reports_a_broken_plugin_example(repo):
    repo.plugin('''
        from wutt.rules import Rule, rule

        @rule("LOCAL901", "always-fires", "warn")
        class AlwaysFires(Rule):
            """Fires on every page.

            ```markdown fail
            Anything.
            ```
            ```markdown pass
            Anything.
            ```
            """

            def check(self, facts):
                for pf in facts.pages.values():
                    yield self.at_line(pf.rel, 1, "Fired.")
        ''')
    repo.write("docs/a.md", "Text.\n")
    assert "LOCAL901" in repo.codes()
    res = repo.cli("rule", "LOCAL901", "--test")
    assert res.exit_code == 1 and "example 2 (pass) got 1 diagnostic" in res.output


def test_ignores_command(repo):
    repo.write("docs/a.md", """
        ---
        wutt:
          ignore: [V101]
        ---
        <!-- wutt: ignore O101 -- explained on the next page -->
        The tiler runs.

        <!-- wutt: ignore-start -->
        The IO queue.
        <!-- wutt: ignore-end -->

        Inline <!-- wutt: ignore "tiler" --> tiler.
        """)
    repo.write("docs/b.md", "Nothing here.\n")
    out = repo.cli("ignores").output
    assert "docs/a.md: whole page ignores V101 (front matter)" in out
    assert "ignore O101  -- explained on the next page\n    covers: The tiler runs." in out
    assert "ignore-start every rule\n    covers: The IO queue." in out
    assert 'ignore "tiler"' in out and out.endswith("4 markers.\n")
    assert repo.cli("ignores", "docs/b.md").output == "0 markers.\n"


def test_spine_formats(repo):
    repo.write("docs/a.md", "A.\n")
    repo.write("docs/b.md", "---\nwutt:\n  requires: [a.md]\n---\nB.\n")
    assert repo.cli("spine").output == "a.md\nb.md  (after a.md)\n"
    assert "p0 --> p1" in repo.cli("spine", "--format", "mermaid").output
    assert json.loads(repo.cli("spine", "--format", "json").output)["requires"] == [["b.md", "a.md"]]
    repo.write("docs/a.md", "---\nwutt:\n  requires: [b.md]\n---\nA.\n")
    res = repo.cli("spine")
    assert res.exit_code == 2 and "cycle" in res.output


def test_term_command_errors_and_options(repo):
    out = repo.cli("term", "show", "IO queue").output
    assert out.startswith("'IO queue' is a rejected form of this term.\nDMA queue (dma_queue)")
    assert "rejected: IO queue" in out
    assert "deprecated: use compute_queue" in repo.cli("term", "show", "dataflow_unit").output
    assert repo.cli("term", "show", "nothing").exit_code == 2
    for args in (["new", "Bad ID", "--name", "x", "--summary", "y"],
                 ["new", "tiler", "--name", "x", "--summary", "y"],
                 ["new", "fresh", "--name", "x", "--summary", "y", "--form", ""],
                 ["rename", "nothing", "other"], ["rename", "tiler", "dma_queue"], ["rename", "tiler", "Bad ID"],
                 ["deprecate", "nothing"], ["deprecate", "tiler", "--by", "nothing"]):
        assert repo.cli("term", *args).exit_code == 2, args
    res = repo.cli("term", "new", "tile_map", "--name", "tile map", "--summary", "Where each tile lives.",
                   "--form", "tile maps", "--reject", "tile table")
    assert res.exit_code == 0
    assert "reject:\n- tile table" in repo.read("docs/glossary/tile_map.yaml")
    assert repo.cli("term", "deprecate", "tile_map", "--by", "tiler").exit_code == 0
    assert "deprecated: tiler" in repo.read("docs/glossary/tile_map.yaml")


def on_windows(repo, *args, stdin=b""):
    """Run wutt as a program whose input and output have the encoding that Windows gives to a pipe."""
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    return subprocess.run([sys.executable, "-m", "wutt", *args], cwd=repo.root, env=env, input=stdin, check=False,
                          capture_output=True)


def test_text_that_windows_cannot_encode(repo):
    """The hook ended with a traceback if an edit had a curly quote in it, and `wutt check` if a page had an arrow."""
    page = repo.write("docs/a.md", "A [日本 → “x”](term:nope).\n")
    data = {"cwd": str(repo.root), "session_id": "s1", "tool_input": {"file_path": str(page), "new_string": "a “b”"}}
    res = on_windows(repo, "hook", "claude", "--event", "post-edit", stdin=json.dumps(data, ensure_ascii=False).encode())
    assert res.returncode == 2 and b"error R101" in res.stderr
    repo.write("docs/glossary/arrow.yaml", "name: 日本 → “x”\nsummary: A name.\n")
    res = on_windows(repo, "term", "list")
    assert res.returncode == 0 and '日本 → "x" (arrow)' in res.stdout.decode()


def test_rules_that_cannot_be_loaded_do_not_pass_their_tests(repo):
    """It tested the built-in rules instead, and said that all was well."""
    repo.plugin("import no_such_module\n")
    res = repo.cli("rule", "--test")
    assert res.exit_code == 2
    assert res.output == "wutt: wutt.yaml:2: plugins: ModuleNotFoundError: No module named 'no_such_module'\n"
    repo.plugin("")
    repo.write("wutt.yaml", "version: 1\nplugins: [tools/plugin.py]\nrules: {nope: warn}\n")
    assert repo.cli("rule", "--test", "O101").exit_code == 0     # the rules are all there, only a setting is wrong


@pytest.mark.parametrize("name", ["bank.yaml", "bank.yml"])
def test_an_entry_that_wutt_cannot_read_is_never_overwritten(repo, name):
    """It isn't among the terms, so an earlier version took its ID for a new one, and its text was lost."""
    broken = "name: bank\nsumary: Written by hand.\n"
    repo.write(f"docs/glossary/{name}", broken)
    repo.write("docs/a.md", "The [tiler](term:tiler).\n")
    for args in (["new", "bank", "--name", "bank", "--summary", "A part."], ["rename", "tiler", "bank"]):
        res = repo.cli("term", *args)
        assert res.exit_code == 2, args
        assert res.output.startswith(f"wutt: docs/glossary/{name} exists, but wutt can't read it: "), args
        assert "so it stays as it is. Repair it, or delete it if nobody needs it.\n" in res.output
    assert repo.read(f"docs/glossary/{name}") == broken
    assert sorted(p.name for p in (repo.root / "docs/glossary").glob("bank.*")) == [name]
    assert "term:tiler" in repo.read("docs/a.md") and (repo.root / "docs/glossary/tiler.yaml").is_file()


def test_terms_that_wutt_does_not_look_for(repo):
    repo.write("docs/glossary/row.yaml", "name: row\nsummary: One line of a memory bank.\n")
    repo.write("docs/glossary/lane.yaml", "name: table\nsummary: A list of tiles.\nforms:\n"
                                          "  - {regex: 'tbl', detect: never}\n")
    repo.write("docs/a.md", "Each row is long. A [row](def:row) is a line. Rows and `row` and [rows](b.md).\n")
    repo.write("docs/b.md", "A row of the memory bank, and a bank row.\n")
    out = repo.cli("term", "list", "--undetected").output
    assert out.startswith("wutt doesn't look for 2 of 9 terms in plain text. They count only where a link marks them:\n")
    assert re.search(r"""
row \(row\) - docs/glossary/row.yaml
  "row" is a common English word: \d\.\d on the Zipf scale, and the limit is 3.0
  written without a link to the term: 5 times on 2 pages

table \(lane\) - docs/glossary/lane.yaml
  "table" is a common English word: \d\.\d on the Zipf scale, and the limit is 3.0
  /tbl/ has `detect: never`
  written without a link to the term: never
""", out)
    assert "- {text: row, detect: always}" in out
    shown = repo.cli("term", "show", "row").output
    assert "forms: row (marked only)" in shown
    assert "in plain text: wutt doesn't look for this term. Written without a link to it: 5 times on 2 pages" in shown
    assert "in plain text" not in repo.cli("term", "show", "tiler").output


def test_a_term_with_one_form_that_counts_is_looked_for(repo):
    out = repo.cli("term", "list", "--undetected").output
    assert out == "wutt looks for all 7 terms in plain text.\n"       # "kind" only in inline code
    out = repo.cli("term", "list").output
    assert "memory bank (mem_bank) - docs/glossary/mem_bank.yaml\n" in out and len(out.splitlines()) == 7


def test_rule_test_names_the_line_where_a_rule_fails(repo):
    path = repo.plugin('''
        from wutt.rules import Rule, rule

        @rule("LOCAL904", "fails", "warn")
        class Fails(Rule):
            """Fails on every page.

            ```markdown fail
            Anything.
            ```
            """

            def check(self, facts):
                yield 1 / 0
        ''')
    res = repo.cli("rule", "LOCAL904", "--test")
    assert res.exit_code == 1
    assert f"example 1 (fail): rule LOCAL904 fails failed at {path}:13: ZeroDivisionError" in res.output


@pytest.mark.parametrize("encode", [str.encode, lambda s: s.replace("\n", "\r\n").encode("utf-8-sig")])
def test_json_names_the_place_of_a_fix_in_the_file_as_it_is(repo, encode):
    """An earlier version gave offsets in the text as wutt reads it, without a byte-order mark and with plain
    newlines, so in some files they were off."""
    text = "The IO queue.\n\n<!-- wutt: ignore O101 -->\nThe IO queue.\n"
    (repo.root / "docs/a.md").write_bytes(encode(text))
    data = json.loads(repo.cli("check", "--select", "V101,I101,O101", "-f", "json").output)
    assert {k: v for k, v in data.items() if k != "diagnostics"} == {"version": 1, "pages": 1, "terms": 7}
    fixes = [(d["code"], d["fix"]) for d in data["diagnostics"]]
    replace = {"col": 5, "end_col": 13, "replacement": "DMA queue"}
    assert fixes == [
        ("V101", {"class": "unsafe", "edits": [{"line": 1, "end_line": 1, **replace}]}),
        ("I101", {"class": "safe", "edits": [{"line": 3, "col": 1, "end_line": 4, "end_col": 1, "replacement": ""}]}),
        ("V101", {"class": "unsafe", "edits": [{"line": 4, "end_line": 4, **replace}]})]


def test_json_says_when_there_was_nothing_to_check(tmp_path):
    r = Repo(tmp_path)
    r.cli("init")
    assert json.loads(r.cli("check", "-f", "json").output) == {"version": 1, "pages": 0, "terms": 0, "diagnostics": []}


def test_rename_updates_reference_style_links(repo):
    repo.write("docs/a.md", f"""
        The [tiler](def:tiler) {LONG}. The [tiler][t], and [t].

        ```
        [t]: term:tiler
        ```

        > [t]:
        >   <term:tiler> 'Not the [tiler]: term:tiler'

        [term:tiler]: term:tiler
        """)
    before = repo.read("docs/a.md")
    res = repo.cli("term", "rename", "tiler", "splitter")
    assert res.exit_code == 0 and "3 links updated" in res.output
    assert repo.read("docs/a.md") == (before.replace("def:tiler", "def:splitter").replace("<term:tiler>", "<term:splitter>")
                                      .replace("[term:tiler]: term:tiler", "[term:tiler]: term:splitter"))
    assert "R101" not in repo.codes()


def test_rename_updates_a_link_after_an_escaped_bracket(repo):
    """wutt took the bracket of the link for the one that is written as an entity, and couldn't find the link then."""
    before = "In &#91;[tiler](term:tiler)&#93;, &lsqb;*a* [tiler](term:tiler), \\[[the &#91;tiler&#93;](def:tiler).\n"
    repo.write("docs/a.md", before)
    res = repo.cli("term", "rename", "tiler", "splitter")
    assert res.exit_code == 0 and "3 links updated" in res.output
    assert repo.read("docs/a.md") == before.replace(":tiler", ":splitter")


def test_rename_names_the_links_it_could_not_update(repo):
    repo.write("docs/a.md", "The [tiler](term:tiler).\n\nThe [tiler](term\\:tiler).\n")
    res = repo.cli("term", "rename", "tiler", "splitter")
    assert res.exit_code == 1 and "Renamed tiler to splitter: 1 link updated." in res.output
    assert "1 place still names tiler, so change it by hand: docs/a.md:3" in res.output


def test_export_json_has_a_version(repo):
    assert json.loads(repo.cli("export", "json").output)["version"] == 1


def test_term_list_follows_the_advice_and_an_empty_glossary(tmp_path):
    r = Repo(tmp_path)
    r.cli("init")
    for option in ([], ["--undetected"]):
        assert r.cli("term", "list", *option).output == "There are no terms in docs/glossary/ yet.\n"
    r.write("docs/glossary/row.yaml", "name: row\nsummary: One line of a memory bank.\n"
                                      "forms:\n  - {text: row, detect: always}\n")
    assert r.cli("term", "list", "--undetected").output == "wutt looks for the only term in plain text.\n"


def test_export_makes_the_folder_and_says_what_it_cannot_write(repo):
    """Both ended with a traceback."""
    assert repo.cli("export", "json", "--out", "build/docs/terms.json").exit_code == 0
    assert "tiler" in json.loads(repo.read("build/docs/terms.json"))["terms"]
    for out in ("docs", "wutt.yaml/terms.json"):          # a folder, and a file in the place of one
        res = repo.cli("export", "json", "--out", out)
        assert res.exit_code == 2 and res.output.startswith(f"wutt: can't write '{out}': "), out
    assert repo.read("wutt.yaml") == "version: 1\n"


def test_export_json_to_stdout_and_unknown_kind(repo):
    repo.write("docs/a.md", "The [tiler](def:tiler) splits tensors.\n")
    data = json.loads(repo.cli("export", "json").output)
    assert data["terms"]["tiler"]["defined_at"] == "docs/a.md:1"
    assert repo.cli("export", "yaml").exit_code == 2


def test_github_and_capped_agent_formats(repo):
    repo.write("docs/a.md", "".join(f"The IO queue number {i}.\n\n" for i in range(25)))
    gh = repo.cli("check", "-f", "github").output.splitlines()
    assert gh[0].startswith("::warning file=docs/a.md,line=1,col=5,title=V101 rejected-form::")
    agent = repo.cli("check", "-f", "agent").output
    total = len(json.loads(repo.cli("check", "-f", "json").output)["diagnostics"])
    assert agent.count("\n  Way out") >= 20 and f"... and {total - 20} more diagnostics." in agent
    assert repo.cli("check", "-f", "yaml").exit_code == 2


def test_hook_edge_cases(repo, capsys):
    assert hooks.answer(CLAUDE, "post-edit", "not json") == 0                     # no file to look at
    assert hook(repo, "post-edit", tool_input={}) == 0
    assert hook(repo, "post-edit", tool_input={"file_path": "docs/new.md"}) == 0   # relative, and clean
    assert hook(repo, "lunch") == 1 and "unknown hook event" in capsys.readouterr().err
    assert hooks.answer(CLAUDE, "post-edit", "[1]") == 0                          # JSON, but not an object


def test_render_variants(repo):
    repo.write("wutt.yaml", "version: 1\nterm-style: highlight\n")
    repo.write("docs/a.html", '<p>The <dfn data-term="tiler">tiler</dfn> splits tensors into tiles.</p>\n'
                              '<p>The <a href="term:tiler">tiler</a> and <a href="term:nothing">this</a>.</p>\n')
    repo.write("docs/img/logo.png", "not really a picture")
    assert repo.cli("render", "--out", "out").exit_code == 0
    repo.write("out/stale.txt", "left over")
    assert repo.cli("render", "--out", "out").exit_code == 0              # wutt wrote it, so it may replace it
    out = repo.root / "out"
    page = (out / "a.html").read_text()
    assert '<span class="term" title="The compiler pass that splits tensors into tiles.">tiler</span>' in page
    assert "<p>The <span" in page and "and this.</p>" in page
    assert (out / "img/logo.png").read_text() == "not really a picture" and not (out / "stale.txt").exists()
    glossary = (out / "glossary.html").read_text()
    assert '<dt id="term-dataflow_unit">dataflow unit <em>(deprecated)</em></dt>' in glossary
    assert 'Use <a href="#term-compute_queue">compute queue</a> instead.</dd>' in glossary
    assert '<a href="a.html#term-tiler">Defined in a.html</a>' in glossary
    repo.write("docs/glossary.md", "My own glossary page.\n")
    repo.cli("render", "--out", "out")
    assert (out / "glossary.md").read_text() == "My own glossary page.\n" and (out / "_glossary.md").exists()


def test_a_bug_in_wutt_does_not_look_like_an_error_in_the_docs(monkeypatch, capsys):
    """Exit code 1 says that the docs have errors."""
    from wutt import cli
    monkeypatch.setattr(cli, "load", lambda *args, **options: 1 / 0)
    monkeypatch.setattr("sys.argv", ["wutt", "check"])
    with pytest.raises(SystemExit) as e:
        cli.main()
    assert e.value.code == 2 and "ZeroDivisionError" in capsys.readouterr().err


def test_a_wrong_option_value_is_a_clean_error(repo):
    """It used to end in a traceback, with the exit code that means "errors found"."""
    repo.write("wutt.yaml", "version: 1\nrules:\n  thin-definition: {min-words: many}\n")
    repo.write("docs/a.md", "Text.\n")
    for args in (["check"], ["config", "show"], ["skill", "context"]):
        res = repo.cli(*args)
        assert "wutt.yaml:3: options for D101 thin-definition: min-words:" in res.output, args
        assert res.exit_code == (0 if args[0] == "skill" else 2) and res.exception.__class__ in (SystemExit, type(None))


def test_rule_names_a_config_it_cannot_read(repo):
    assert repo.cli("rule", "O101", "-c", "missing.yaml").exit_code == 2
    repo.write("wutt.yaml", "version: 1\nrules:\n  X999: error\n")
    res = repo.cli("rule", "O101")
    assert res.exit_code == 0 and "O101 undefined-term" in res.stdout          # the documentation is there all the same
    assert "wutt.yaml:3: 'X999' is not a rule" in res.stderr and "In this project" not in res.stdout


def test_render_keeps_a_file_with_the_name_of_the_glossary_page(repo):
    """A page that the project excludes is copied too, and the glossary used to replace it."""
    repo.write("wutt.yaml", "version: 1\nexclude: [glossary.md, _glossary.md]\n")
    repo.write("docs/a.md", "The [tiler](term:tiler).\n")
    repo.write("docs/glossary.md", "Mine.\n")
    repo.write("docs/_glossary.md", "Mine too.\n")
    assert repo.cli("render", "--out", "out").exit_code == 0
    assert repo.read("out/glossary.md") == "Mine.\n" and repo.read("out/_glossary.md") == "Mine too.\n"
    assert "# Glossary" in repo.read("out/__glossary.md")
    assert "](__glossary.md#term-tiler" in repo.read("out/a.md")


BAD = "The [x](term:nope).\n"


@pytest.mark.parametrize("path, said", [
    ("README.md", "'README.md' isn't one of this project's pages or term entries, so wutt skipped it."),
    ("docs/diagram.svg", "'docs/diagram.svg' isn't one of this project's pages or term entries, so wutt skipped it."),
    ("docs/drafts/b.md", "'docs/drafts/b.md' isn't one of this project's pages or term entries, so wutt skipped it."),
    ("src", "'src' has none of this project's pages or term entries in it, so wutt skipped it."),
])
@pytest.mark.parametrize("command", ["check", "ignores"])
def test_a_path_without_docs_does_not_look_clean(repo, command, path, said):
    """wutt reported 0 errors, although it hadn't looked at the file."""
    repo.write("wutt.yaml", "version: 1\nexclude: [drafts/]\n")
    for name in ("README.md", "docs/diagram.svg", "docs/drafts/b.md", "src/notes.md"):
        repo.write(name, BAD)
    res = repo.cli(command, path)
    assert res.exit_code == 2 and res.stdout == ""
    assert res.stderr == (f"wutt: {said}\nwutt: there is nothing left to look at. In wutt.yaml, `docs`, `include` and "
                          "`exclude` say which files are pages.\n")


def test_a_path_without_docs_next_to_a_page_is_named(repo):
    """A shell makes such a list from docs/*."""
    repo.write("docs/a.md", BAD)
    repo.write("docs/diagram.svg", "<svg/>\n")
    res = repo.cli("check", "docs/diagram.svg", "docs/a.md")
    assert res.exit_code == 1 and "docs/a.md:1:6: error R101" in res.stdout
    assert res.stderr == ("wutt: 'docs/diagram.svg' isn't one of this project's pages or term entries, so wutt skipped "
                          "it.\n")


def test_every_file_that_wutt_reads_can_be_checked_alone(repo):
    repo.write("docs/a.md", "Text.\n")
    repo.write("docs/glossary/broken.yaml", "nam: broken\n")
    for path, code in (("wutt.yaml", 0), ("docs/a.md", 0), ("docs/glossary/tiler.yaml", 0), (".", 1), ("docs", 1),
                       ("docs/glossary/broken.yaml", 1), ("docs/glossary", 1)):
        res = repo.cli("check", path)
        assert (res.exit_code, res.stderr) == (code, ""), path


def test_docs_outside_the_project_folder_can_be_named(repo):
    """wutt dropped each path that wasn't below wutt.yaml, and so reported 0 errors."""
    repo.write("project/wutt.yaml", "version: 1\ndocs: ../pages\nglossary: ../terms\n")
    repo.write("pages/hw/a.md", BAD)
    repo.write("terms/tiler.yaml", "nam: tiler\n")
    for path, code in (("../pages", "R101"), ("../pages/hw/a.md", "R101"), ("../terms", "G101"),
                       ("../terms/tiler.yaml", "G101")):
        res = Repo(repo.root / "project").cli("check", path)
        assert res.exit_code == 1 and set(re.findall(r" error (\w+)", res.stdout)) == {code}, path


@pytest.mark.parametrize("path", ["docs/readme.md", "README.md"])
def test_a_symlinked_page_can_be_named_by_either_file(repo, path):
    """The hooks count an edit of either, too."""
    repo.write("README.md", BAD)
    try:
        (repo.root / "docs/readme.md").symlink_to(Path("../README.md"))   # Windows needs backslashes
    except OSError:
        pytest.skip("this system doesn't let everybody make symlinks")
    assert "docs/readme.md:1:6: error R101" in repo.cli("check", path).stdout
