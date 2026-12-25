"""Registering rules, and loading plugins."""

import re

import pytest
from conftest import Repo

from wutt import rules
from wutt.glossary import plurals


def test_rule_registration_errors():
    rules.load_builtin()
    with pytest.raises(ValueError, match="rule code 'bad' must be letters followed by digits"):
        rules.rule("bad", "bad-rule", "warn")(type("Bad", (rules.Rule,), {}))
    with pytest.raises(ValueError, match="rule 'O101' is registered twice"):
        rules.rule("O101", "another-name", "warn")(type("Other", (rules.Rule,), {}))
    assert rules.REGISTRY["O101"].name == "undefined-term"


def test_plugin_that_is_not_python_is_a_clean_error(tmp_path):
    r = Repo(tmp_path)
    (tmp_path / "docs").mkdir()
    r.write("wutt.yaml", "version: 1\nplugins: [tools/plugin.txt]\n")
    r.write("tools/plugin.txt", "not python")
    res = r.cli("check")
    assert res.exit_code == 2 and "can't load plugin" in res.output


def test_entry_point_plugins_are_loaded(monkeypatch):
    loaded = []

    class EntryPoint:
        def load(self):
            loaded.append(True)

    monkeypatch.setattr(rules, "entry_points", lambda group: [EntryPoint()] if group == "wutt.rules" else [])
    rules.load_plugins([])
    assert loaded == [True]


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
    rules.load_builtin()
    built_in = [r for r in rules.REGISTRY.values() if r.__module__.startswith("wutt.rules.")]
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
    try:
        assert "Status: stable\n" in repo.cli("rule", "NOVERSION1").output
    finally:
        rules.REGISTRY.pop("NOVERSION1", None)
        rules.BY_NAME.pop("no-version", None)


def plugin(repo, text):
    repo.write("wutt.yaml", "version: 1\nplugins: [tools/plugin.py]\n")
    repo.write("tools/plugin.py", text)


OPTIONS = '''
    from __future__ import annotations

    from typing import Literal

    from wutt.rules import Rule, RuleOptions, rule


    @rule("LOCAL903", "with-options", "warn")
    class WithOptions(Rule):
        """A rule of the project's own."""

        class Options(RuleOptions):
            scope: Literal["page", "section"] = "page"  # where to look

        def check(self, facts):
            yield self.at_line("docs/a.md", 1, f"Looked in the {self.opts.scope}.")
    '''


def test_a_plugin_rule_with_options(repo):
    """An earlier version couldn't show such a rule, nor read its options if the plugin postponed its annotations."""
    plugin(repo, OPTIONS)
    repo.write("docs/a.md", "Text.\n")
    try:
        assert "Looked in the page." in repo.cli("check").output
        assert "  scope = 'page'  (default \"page\")  where to look" in repo.cli("rule", "LOCAL903").output
    finally:
        rules.BY_NAME.pop(rules.REGISTRY.pop("LOCAL903").name)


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
