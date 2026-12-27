import pytest

from wutt import rules
from wutt.config import ConfigError, Settings

R = rules.built_in()


def settings(repo, text, **kw):
    repo.write("wutt.yaml", text)
    facts = repo.facts()
    return Settings.from_facts(facts, **kw)


def test_defaults_and_specificity(repo):
    s = settings(repo, "version: 1\nrules:\n  O: error\n  O104: warn\n  undefined-term: off\n")
    assert (s.level(R["O102"]), s.level(R["O104"]), s.level(R["O101"]), s.level(R["G101"])) == \
        ("error", "warn", "off", "error")


def test_project_overrides_presets_and_preview(repo):
    s = settings(repo, "version: 1\nextends: [strict]\nrules:\n  O: warn\n")
    assert s.level(R["O101"]) == "warn"          # project category beats preset code-level setting
    assert s.level(R["H101"]) == "warn"          # strict turns everything on
    assert s.level(R["O111"]) == "off"           # preview rules need `preview: true`
    s = settings(repo, "version: 1\nextends: [minimal]\n")
    assert (s.level(R["O101"]), s.level(R["R101"])) == ("off", "error")


PREVIEW = "O111 missing-requirement is a preview rule, so it doesn't run. Set `preview: true` in wutt.yaml to use it."


@pytest.mark.parametrize("kw", [{"select": ["O111"]}, {"select": ["O101", "missing-requirement"]},
                                {"extend_select": ["O111"]}])
def test_asking_for_a_preview_rule_without_preview_is_an_error(repo, kw):
    """An earlier version ran nothing and reported 0 errors."""
    with pytest.raises(ConfigError) as e:
        settings(repo, "version: 1\n", **kw)
    assert str(e.value) == f"command line: {PREVIEW}"
    settings(repo, "version: 1\npreview: true\n", **kw)


def test_a_preview_rule_turned_on_in_the_config_without_preview_is_named(repo):
    text = "version: 1\nrules:\n  O111: error\nper-file-rules:\n  'log/**': {missing-requirement: warn}\n"
    assert settings(repo, text).not_run() == [f"wutt.yaml:3: {PREVIEW}", f"wutt.yaml:5: {PREVIEW}"]
    assert settings(repo, text + "preview: true\n").not_run() == []
    text = "version: 1\nrules:\n  O111: {min-terms: 4}\nper-file-rules:\n  'log/**': {O111: off}\n"
    assert settings(repo, text).not_run() == []           # neither turns it on


def test_a_category_leaves_preview_rules_out_quietly(repo):
    s = settings(repo, "version: 1\nextends: [strict]\nrules:\n  O: warn\n  all: warn\n", select=["O"],
                 extend_select=["all"], ignore=["O111"])
    assert s.not_run() == [] and s.level(R["O111"]) == "off"


def test_per_file_rules(repo):
    s = settings(repo, "version: 1\nper-file-rules:\n  'log/**': {O: off}\n")
    assert (s.level(R["O101"], "log/2026.md"), s.level(R["O101"], "a.md")) == ("off", "warn")


def test_cli_selection(repo):
    s = settings(repo, "version: 1\n", select=["O101", "H"], ignore=["H104"])
    assert (s.level(R["O101"]), s.level(R["H101"]), s.level(R["H104"]), s.level(R["G101"])) == \
        ("warn", "warn", "off", "off")
    s = settings(repo, "version: 1\n", extend_select=["H101"])
    assert s.level(R["H101"]) == "warn"


def test_options_are_validated_and_merged(repo):
    s = settings(repo, "version: 1\nrules:\n  H103: {max: 3}\n  repeated-highlight: {scope: section}\n")
    opts = s.options(R["H103"])
    assert (opts.max, opts.scope) == (3, "section")
    with pytest.raises(ConfigError, match="H103"):
        settings(repo, "version: 1\nrules:\n  H103: {maximum: 3}\n")


@pytest.mark.parametrize("text,match", [
    ("version: 1\nrules:\n  X999: warn\n", "not a rule"),
    ("version: 1\nrules:\n  O101: loud\n", "not a level"),
    ("version: 1\nrules:\n  O: {max: 1}\n", "options can only be set for one rule"),
    ("version: 1\nunknown: 1\n", "unknown"),
])
def test_config_errors(repo, text, match):
    with pytest.raises(ConfigError, match=match):
        settings(repo, text)


@pytest.mark.parametrize("text,message", [
    ("version: 2\n", "wutt.yaml:1: version: Input should be 1"),
    ("version: 1\nrules:\n  O101: warn\n  X999: warn\n", "wutt.yaml:4: 'X999' is not a rule, rule name, category or 'all'"),
    ("version: 1\nrules:\n  O101: loud\n", "wutt.yaml:3: 'loud' is not a level; use off, warn or error"),
    ("version: 1\nrules:\n  O101: {level: loud}\n", "wutt.yaml:3: 'loud' is not a level; use off, warn or error"),
    ("version: 1\nrules:\n  O101: [1, 2]\n", "wutt.yaml:3: expected a level or a mapping with `level` and options"),
    ("version: 1\nrules: {}\nunknown: 1\n", "wutt.yaml:3: unknown: Extra inputs are not permitted"),
    ("version: 1\nrules: [\n", "wutt.yaml:3: YAML error: expected the node content, but found '<stream end>'"),
    ("version: 1\nper-file-rules:\n  'log/**':\n    O101: warn\n    H103: {max: 3}\n",
     "wutt.yaml:5: per-file-rules take levels only; set options under `rules`"),
    ("version: 1\nper-file-rules:\n  'log/**':\n    O101: warn\n    X1: off\n",
     "wutt.yaml:5: 'X1' is not a rule, rule name, category or 'all'"),
    ("version: 1\nfix:\n  unfixable:\n    - V101\n    - rejected-from\n",
     "wutt.yaml:5: 'rejected-from' is not a rule, rule name, category or 'all'"),
    ("version: 1\nexclude: [log/, '!']\n", "wutt.yaml:2: exclude: '!' is not a pattern as in .gitignore"),
    ("version: 1\nexclude: ['[z-a].md']\n", "wutt.yaml:2: exclude: '[z-a].md' is not a pattern as in .gitignore"),
    ("version: 1\ninclude: ['\\']\n", "wutt.yaml:2: include: '\\' is not a pattern as in .gitignore"),
    ("version: 1\nper-file-rules:\n  '!': {O: off}\n",
     "wutt.yaml:2: per-file-rules: '!' is not a pattern as in .gitignore"),
])
def test_config_errors_say_where(repo, text, message):
    with pytest.raises(ConfigError) as e:
        settings(repo, text)
    assert str(e.value) == message


def test_unknown_preset_says_where_and_what_exists(repo):
    with pytest.raises(ConfigError) as e:
        settings(repo, "version: 1\nextends: [recommended, team.yaml]\n")
    assert str(e.value) == (f"wutt.yaml:2: preset 'team.yaml' not found; it is neither a built-in preset "
                            f"(minimal, recommended, strict) nor a file at {repo.root / 'team.yaml'}")


def test_unknown_command_line_selector(repo):
    with pytest.raises(ConfigError) as e:
        settings(repo, "version: 1\n", ignore=["O1O1"])
    assert str(e.value) == "command line: 'O1O1' is not a rule, rule name, category or 'all'"


def test_false_is_off_in_rules_and_per_file_rules(repo):
    s = settings(repo, "version: 1\nrules:\n  O104: false\n  O102: {level: false}\nper-file-rules:\n"
                       "  'log/**': {O101: false}\n")
    assert s.explain(R["O104"]) == ("off", "wutt.yaml:3")
    assert s.explain(R["O102"]) == ("off", "wutt.yaml:4")          # the schema allowed it, but wutt didn't
    assert s.explain(R["O101"], "log/a.md") == ("off", "wutt.yaml:6")


def test_config_show_names_the_source_of_every_setting(repo, snapshot):
    repo.write("team.yaml", "rules:\n  H: warn\n  H104: off\n")
    repo.write("wutt.yaml", """
        version: 1
        extends: [recommended, team.yaml]
        rules:
          O: error
          O104: false
          repeated-highlight: {max: 3}
        per-file-rules:
          'log/**':
            O101: off
        """)
    repo.write("docs/log/a.md", "Notes.\n")
    assert repo.cli("config", "show").output == snapshot
    assert repo.cli("config", "show", "docs/log/a.md").output == snapshot
