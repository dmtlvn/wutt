"""Registering rules, and loading plugins."""

import os
import re
import sys

import pytest
from conftest import Repo

from wutt import plugins, rules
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
        own = {r.code for r in plugins.load([plugin], ["wutt-test-package"])} - {r.code for r in rules.built_in()}
        assert own == {"PACKAGE1", "HELPER1"}, plugin
    assert [r.code for r in plugins.load([])] == [r.code for r in rules.built_in()]


def install(repo, package, module):
    """What pip leaves behind for a package with rules, in a folder on Python's path."""
    info = f"lib/{re.sub('[-.]', '_', package)}-1.0.dist-info"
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
    for named, runs in (("[]", False), ("[tools/plugin.py]", False), ("[wutt-test-named]", True),
                        ("[tools/plugin.py, wutt_test_named]", True)):
        repo.write("wutt.yaml", f"version: 1\nplugins: {named}\n")
        assert ("The package ran." in repo.cli("check").output) == runs, named
    repo.write("wutt.yaml", "version: 1\nplugins: [wutt-test-nmaed]\n")
    res = repo.cli("check")
    assert res.exit_code == 2
    assert res.output == ("wutt: wutt.yaml:2: plugins: no installed package called 'wutt-test-nmaed' has rules for wutt. "
                          "A file needs a path, such as tools/rules.py.\n")


RULE = """
from wutt.rules import Rule, rule

@rule("{code}", "{name}", "error")
class Mine(Rule):
    def check(self, facts):
        yield self.at_line("docs/a.md", 1, "{says}")
"""


@pytest.mark.parametrize("add", ["insert(0, ", "append("])
def test_each_project_has_its_own_version_of_the_modules_its_plugin_imports(tmp_path, monkeypatch, add):
    """Python runs a module once, so two worktrees shared the modules of the first, and the second had no rules."""
    monkeypatch.setattr("sys.path", [*sys.path])
    for name in ("one", "two"):
        r = Repo(tmp_path / name)
        r.write("wutt.yaml", "version: 1\nplugins: [tools/plugin.py]\n")
        r.write("docs/a.md", "Text.\n")
        r.write("docs/glossary/tiler.yaml", "name: tiler\nsummary: The pass that splits tensors.\n")
        r.write("tools/plugin.py", f"""
            import sys
            from pathlib import Path
            sys.path.{add}str(Path(__file__).parent))
            import wutt_own_rules.titles
            """)
        r.write("tools/wutt_own_rules/__init__.py", "")
        r.write("tools/wutt_own_rules/words.py", f"SAYS = 'I am {name}.'\n")
        r.write("tools/wutt_own_rules/titles.py", RULE.format(code="LOCAL910", name="own", says="{SAYS}").replace(
            '"{SAYS}"', "SAYS") + "\nfrom .words import SAYS\n")
    for name in ("one", "two", "one"):
        found = [d.message for d in Repo(tmp_path / name).check() if d.code == "LOCAL910"]
        assert found == [f"I am {name}."]


def test_installed_modules_are_not_run_again_for_the_next_project(tmp_path, monkeypatch):
    """Some, such as numpy, can't be."""
    lib = Repo(tmp_path)
    lib.write("lib/wutt_test_library.py", "")
    monkeypatch.syspath_prepend(tmp_path / "lib")
    seen = []
    for name in ("one", "two"):
        plugins.load([lib.write(f"{name}.py", "import wutt_test_library\n")])
        seen.append(sys.modules["wutt_test_library"])
    assert seen[0] is seen[1]


@pytest.mark.parametrize("order", ["a.py, tools/b.py", "b.py, tools/a.py"])
@pytest.mark.parametrize("line", ["import wutt_b", "from wutt_b import Mine"])
def test_a_plugin_may_import_another_one(repo, monkeypatch, order, line):
    """Python then runs that file twice, under two names, and wutt took the two for different rules."""
    monkeypatch.syspath_prepend(repo.root / "tools")
    repo.write("docs/a.md", "Text.\n")
    repo.write("tools/a.py", line + "\n")
    repo.write("tools/wutt_b.py", RULE.format(code="LOCAL911", name="shared", says="Once."))
    repo.write("wutt.yaml", f"version: 1\nplugins: [tools/{order}]\n".replace("b.py", "wutt_b.py"))
    assert repo.cli("check").output.count("Once.") == 1


def test_one_file_cannot_bring_two_rules_with_one_code(repo):
    text = RULE.format(code="LOCAL912", name="first", says="1") + RULE.format(code="LOCAL912", name="second", says="2")
    plugin(repo, text)
    res = repo.cli("check")
    assert res.exit_code == 2 and "rule 'LOCAL912' is registered twice" in res.output


def test_a_package_without_rules_is_an_error(repo, monkeypatch):
    """A check would otherwise pass because rules are missing (ADR 0029)."""
    repo.write("lib/wutt_test_empty.py", "")
    install(repo, "wutt-test-empty", "wutt_test_empty")
    repo.write("lib/wutt_test_full.py", RULE.format(code="PACKAGE3", name="in-package", says="Ran."))
    install(repo, "wutt-test-full", "wutt_test_full")
    monkeypatch.syspath_prepend(repo.root / "lib")
    repo.write("docs/a.md", "Text.\n")
    repo.write("wutt.yaml", "version: 1\nplugins: [wutt-test-empty]\n")
    res = repo.cli("check")
    assert res.exit_code == 2
    assert res.output == ("wutt: wutt.yaml:2: plugins: the package 'wutt-test-empty' brings no rules, although its "
                          "'wutt.rules' entry point names wutt_test_empty.\n")
    repo.write("tools/plugin.py", "import wutt_test_full\n")   # it has rules, even if a plugin was first to import it
    repo.write("wutt.yaml", "version: 1\nplugins: [tools/plugin.py, wutt-test-full]\n")
    assert repo.cli("check").output.count("Ran.") == 1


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
