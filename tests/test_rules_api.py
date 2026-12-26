"""Registering rules, and loading plugins."""

import os
import re

import pytest
from conftest import Repo

from wutt import rules
from wutt.words import plurals


def test_rule_registration_errors():
    built_in = rules.built_in()
    with pytest.raises(ValueError, match="rule code 'bad' must be letters followed by digits"):
        rules.rule("bad", "bad-rule", "warn")(type("Bad", (rules.Rule,), {}))
    for code, name in (("O101", "another-name"), ("LOCAL1", "undefined-term")):
        other = rules.rule(code, name, "warn")(type("Other", (rules.Rule,), {}))
        with pytest.raises(ValueError, match=f"rule '{'O101' if code == 'O101' else name}' is registered twice"):
            rules.RuleSet([*built_in, other])
    assert built_in["O101"].name == "undefined-term"


def test_plugin_that_is_not_python_is_a_clean_error(tmp_path):
    r = Repo(tmp_path)
    (tmp_path / "docs").mkdir()
    r.write("wutt.yaml", "version: 1\nplugins: [tools/plugin.txt]\n")
    r.write("tools/plugin.txt", "not python")
    res = r.cli("check")
    assert res.exit_code == 2 and "can't load plugin" in res.output


def test_rules_from_a_package_and_from_modules_a_plugin_imports(repo, monkeypatch):
    """Python runs an imported module only once, but a project is loaded again after each fix, and a package or a
    helper may serve two projects."""
    def text(code):
        return f"""
            from wutt.rules import Rule, rule

            @rule("{code}", "{code.lower()}", "warn")
            class Mine(Rule):
                def check(self, facts):
                    return iter(())
            """
    repo.write("lib/wutt_test_package.py", text("PACKAGE1"))
    repo.write("lib/wutt_test_helper.py", text("HELPER1"))
    monkeypatch.syspath_prepend(repo.root / "lib")
    install(repo, "Wutt_Test.Package", "wutt_test_package")
    direct = repo.write("tools/direct.py", "from wutt_test_helper import Mine\n")
    indirect = repo.write("tools/indirect.py", "import wutt_test_helper\n")
    for plugin in (indirect, indirect, direct):
        own = {r.code for r in rules.load([plugin], ["wutt-test-package"])} - {r.code for r in rules.built_in()}
        assert own == {"PACKAGE1", "HELPER1"}, plugin
    assert [r.code for r in rules.load([])] == [r.code for r in rules.built_in()]


def install(repo, package, module):
    """What pip leaves behind for a package with rules, in a folder on Python's path."""
    info = f"lib/{package}-1.0.dist-info"
    repo.write(f"{info}/METADATA", f"Metadata-Version: 2.1\nName: {package}\nVersion: 1.0\n")
    repo.write(f"{info}/entry_points.txt", f"[wutt.rules]\nrules = {module}\n")


def test_rules_from_a_package_run_only_if_the_settings_name_it(repo, monkeypatch):
    """An earlier version ran those of every installed package, but only in projects with a plugin file."""
    repo.write("lib/wutt_test_named.py", """
        from wutt.rules import Rule, rule

        @rule("PACKAGE2", "from-a-package", "warn")
        class FromAPackage(Rule):
            def check(self, facts):
                yield self.at_line("docs/a.md", 1, "The package ran.")
        """)
    install(repo, "wutt-test-named", "wutt_test_named")
    monkeypatch.syspath_prepend(repo.root / "lib")
    repo.write("docs/a.md", "Text.\n")
    repo.write("tools/plugin.py", "")
    for plugins, runs in (("[]", False), ("[tools/plugin.py]", False), ("[wutt-test-named]", True),
                          ("[tools/plugin.py, wutt_test_named]", True)):
        repo.write("wutt.yaml", f"version: 1\nplugins: {plugins}\n")
        assert ("The package ran." in repo.cli("check").output) == runs, plugins
    repo.write("wutt.yaml", "version: 1\nplugins: [wutt-test-nmaed]\n")
    res = repo.cli("check")
    assert res.exit_code == 2
    assert res.output == ("wutt: wutt.yaml:2: plugins: no installed package called 'wutt-test-nmaed' has rules for wutt. "
                          "A file needs a path, such as tools/rules.py.\n")


def test_a_changed_plugin_is_read_again(repo):
    plugin(repo, OPTIONS)
    repo.write("docs/a.md", "Text.\n")
    assert "Looked in the page." in repo.cli("check").output
    path = repo.write("tools/plugin.py", OPTIONS.replace("Looked in", "Read"))
    os.utime(path, (1, 1))   # in case both were written within one tick of the clock
    assert "Read the page." in repo.cli("check").output


def test_plurals_include_classical_forms():
    assert {"schemas", "schemata"} <= set(plurals("schema"))
    assert {"formulas", "formulae"} <= set(plurals("formula"))


def test_plugin_with_an_error_is_a_clean_error(tmp_path):
    r = Repo(tmp_path)
    (tmp_path / "docs").mkdir()
    r.write("wutt.yaml", "version: 1\nplugins: [tools/plugin.py]\n")
    r.write("tools/plugin.py", "def broken(:\n")
    res = r.cli("check")
    assert res.exit_code == 2 and "plugins: SyntaxError" in res.output


def test_built_in_rules_name_the_version_they_came_with(repo):
    built_in = list(rules.built_in())
    assert len(built_in) > 30
    assert [r.code for r in built_in if not re.fullmatch(r"\d+\.\d+\.\d+", r.since or "")] == []
    assert "Status: stable   Since: 0.9.0\n" in repo.cli("rule", "O101").output


def test_a_plugin_rule_has_no_version_of_wutt(repo):
    repo.write("wutt.yaml", "version: 1\nplugins: [tools/plugin.py]\n")
    repo.write("tools/plugin.py", '''
        from wutt.rules import Rule, rule


        @rule("NOVERSION1", "no-version", "warn")
        class NoVersion(Rule):
            """A rule of the project's own."""

            def check(self, facts):
                return iter(())
        ''')
    assert "Status: stable\n" in repo.cli("rule", "NOVERSION1").output


def plugin(repo, text):
    repo.write("wutt.yaml", "version: 1\nplugins: [tools/plugin.py]\n")
    repo.write("tools/plugin.py", text)


OPTIONS = '''
    from __future__ import annotations

    from typing import Literal

    from pydantic import Field

    from wutt.rules import Rule, RuleOptions, rule


    @rule("LOCAL903", "with-options", "warn")
    class WithOptions(Rule):
        """A rule of the project's own."""

        class Options(RuleOptions):
            scope: Literal["page", "section"] = Field("page", description="where to look")

        def check(self, facts):
            yield self.at_line("docs/a.md", 1, f"Looked in the {self.opts.scope}.")
    '''


def test_a_plugin_rule_with_options(repo):
    """An earlier version couldn't show such a rule, nor read its options if the plugin postponed its annotations."""
    plugin(repo, OPTIONS)
    repo.write("docs/a.md", "Text.\n")
    assert "Looked in the page." in repo.cli("check").output
    assert "  scope = 'page'  (default \"page\")  where to look" in repo.cli("rule", "LOCAL903").output


def test_a_plugin_cannot_replace_a_built_in_rule(repo):
    """An earlier version let it, if the classes had the same name, and unknown terms then went unnoticed."""
    plugin(repo, '''
        from wutt.rules import Rule, rule

        @rule("R101", "unknown-term", "error")
        class UnknownTerm(Rule):
            """Takes the place of a built-in rule."""

            def check(self, facts):
                return iter(())
        ''')
    res = repo.cli("check")
    assert res.exit_code == 2 and "rule 'R101' is registered twice" in res.output


def test_ways_out_for_text_in_html_show_no_markdown(repo):
    """The fixes knew HTML, but the advice next to them didn't."""
    repo.write("wutt.yaml", "version: 1\npreview: true\nrules: {all: warn}\n")
    repo.write("docs/deep.html", '<p>A <dfn data-term="mem_bank">memory bank</dfn>.</p><a href="far.html">Next</a>')
    repo.write("docs/far.html", '<p>A <dfn data-term="mem_channel">memory channel</dfn>.</p>')
    repo.write("docs/a.html", """
        <meta name="wutt-requires" content="b.html">
        <p>The tiler &amp; the memory bank. A <a href="deep.html">memory channel</a>.</p>
        <p>The <a href="fwd:compute_queue">compute queue</a> and <a href="term:tiler">that thing</a>.</p>
        <p>The compute queue. A <dfn data-term="mem_bank">memory bank</dfn>.</p>
        """)
    repo.write("docs/b.html", '<meta name="wutt-requires" content="c.html"><p>Text.</p>')
    repo.write("docs/c.html", '<p>The <dfn data-term="dma_queue">DMA queue</dfn> and the tiler.</p>')
    found = repo.check()
    assert {"O101", "O102", "O104", "R102", "R103", "D103", "H101"} <= {d.code for d in found}
    ways = [w for d in found for w in d.ways]
    assert [w for w in ways if "](" in w or "front matter" in w] == []
    assert any('<dfn data-term="tiler">tiler</dfn>' in w for w in ways)
