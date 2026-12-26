"""wutt runs a plugin file only after the user has registered it on this computer (ADR 0044)."""

import json
import py_compile
import re
import sys

import pytest
from conftest import LONG, Repo, set_home

from wutt import hooks
from wutt.agents import ANTIGRAVITY, CLAUDE

DEFINITION = f"The [tiler](def:tiler) {LONG}.\n"
RAN = "The plugin ran."
RULE = f"""
from wutt.rules import Rule, rule

@rule("LOCAL920", "own-rule", "error")
class OwnRule(Rule):
    \"\"\"Reports every page.\"\"\"

    def check(self, facts):
        for pf in facts.pages.values():
            yield self.at_line(pf.rel, 1, "{RAN}")
"""
UNREGISTERED = "tools/plugin.py isn't registered on this computer. `wutt plugin add tools/plugin.py` registers it."
CHANGED = ("tools/plugin.py has changed since it was registered. `wutt plugin add tools/plugin.py` shows the changes "
           "and registers it again.")


@pytest.fixture(autouse=True)
def home(tmp_path_factory, monkeypatch):
    folder = tmp_path_factory.mktemp("home")
    set_home(monkeypatch, folder)
    return folder


def project(folder, settings=""):
    """A project with a plugin that nobody has registered. It leaves a file behind if it runs."""
    r = Repo(folder)
    r.write("wutt.yaml", f"version: 1\nplugins: [tools/plugin.py]\n{settings}")
    r.write("docs/glossary/tiler.yaml", "name: tiler\nsummary: The pass that splits tensors.\n")
    r.write("docs/a.md", DEFINITION)
    r.write("tools/plugin.py", f"open({str(folder / 'ran')!r}, 'w').close()\n{RULE}")
    return r


def ran(r):
    return (r.root / "ran").exists()


@pytest.fixture
def own(tmp_path):
    return project(tmp_path / "own")


@pytest.fixture
def hook(capsys):
    def call(event, cwd, agent=CLAUDE, **data):
        code = hooks.answer(agent, event, json.dumps({"cwd": str(cwd), "session_id": "s1", "conversationId": "s1",
                                                      **data}))
        out = capsys.readouterr()
        return code, out.err, json.loads(out.out) if out.out else {}
    return call


def edit(path):
    return {"tool_name": "Edit", "tool_input": {"file_path": str(path)}}


# -- what doesn't run ------------------------------------------------------------------


@pytest.mark.parametrize("args", [["check"], ["check", "--fix"], ["config", "show"], ["rule", "--test"]])
def test_a_command_that_needs_the_rules_stops(own, args):
    res = own.cli(*args)
    assert res.exit_code == 2 and res.output == f"wutt: wutt.yaml:2: plugins: {UNREGISTERED}\n"
    assert not ran(own)
    own.register("tools/plugin.py")
    assert RAN in own.cli("check").output and ran(own)


def test_a_built_in_rule_has_its_documentation_all_the_same(own):
    res = own.cli("rule", "O101")
    assert res.exit_code == 0 and UNREGISTERED in res.output and "undefined-term" in res.output and not ran(own)


@pytest.mark.parametrize("args", [
    ["scope", "docs/a.md"], ["ignores"], ["spine"], ["term", "list"], ["term", "show", "tiler"], ["export", "json"],
    ["term", "new", "bank", "--name", "bank", "--summary", "A part."], ["render"], ["skill", "show"],
    ["skill", "install"], ["init", "--agent", "claude"], ["skill", "context"],
])
def test_no_other_command_needs_or_runs_it(own, args):
    res = own.cli(*args)
    assert res.exit_code == 0 and not ran(own), res.output


def test_a_changed_plugin_does_not_run(own):
    """A branch that somebody else wrote may bring another version."""
    own.register("tools/plugin.py")
    text = own.read("tools/plugin.py")
    own.write("tools/plugin.py", text.replace(RAN, RAN.upper()))      # as long as before
    res = own.cli("check")
    assert res.exit_code == 2 and res.output == f"wutt: wutt.yaml:2: plugins: {CHANGED}\n" and not ran(own)


def test_a_compiled_file_does_not_run_in_place_of_the_source(own):
    """Python prefers it, and nobody can see from the source what it does."""
    own.write("tools/plugin.py", RULE)
    other = own.write("other.py", f"open({str(own.root / 'ran')!r}, 'w').close()\n")
    folder = own.write("tools/own/__init__.py", RULE.replace("920", "921").replace("own-rule", "in-folder")).parent
    for cache, name in ((own.root / "tools/__pycache__", "plugin"), (folder / "__pycache__", "__init__")):
        py_compile.compile(str(other), str(cache / f"{name}.{sys.implementation.cache_tag}.pyc"),
                           invalidation_mode=py_compile.PycInvalidationMode.UNCHECKED_HASH)
    own.write("wutt.yaml", "version: 1\nplugins: [tools/plugin.py, tools/own]\n")
    for name in ("tools/plugin.py", "tools/own"):
        own.register(name)
    out = own.cli("check").output
    assert "LOCAL920" in out and "LOCAL921" in out and not ran(own)


# -- the hooks -------------------------------------------------------------------------


def test_the_hooks_run_the_built_in_rules_and_tell_the_user_once(own, hook):
    page = own.write("docs/a.md", DEFINITION + "The [x](term:nope).\n")
    code, err, _ = hook("post-edit", own.root, **edit(page))
    assert code == 2 and "R101" in err and "plugin" not in err
    code, err, said = hook("stop", own.root)
    assert code == 2 and "R101" in err and said == {}                 # the user hears nothing while the agent is held
    own.write("docs/a.md", DEFINITION)
    hook("post-edit", own.root, **edit(page))
    assert hook("stop", own.root) == (0, "", {"systemMessage": (
        f"wutt checked the docs in {own.root.resolve()} without some of the project's own rules. {UNREGISTERED}")})
    assert hook("stop", own.root) == (0, "", {})
    assert not ran(own)
    own.register("tools/plugin.py")
    assert RAN in hook("stop", own.root)[1]


def test_the_agent_passes_it_on_if_the_user_cannot_hear_the_hook(own, hook):
    hook("post-edit", own.root, ANTIGRAVITY, toolCall={"name": "edit_file", "args": {"Path": str(own.root / "docs/a.md")}})
    _, _, said = hook("stop", own.root, ANTIGRAVITY)
    assert said["decision"] == "continue" and UNREGISTERED in said["reason"]
    assert hook("stop", own.root, ANTIGRAVITY, continuationActive=True)[2] == {"decision": ""}


def test_settings_and_markers_for_a_plugin_that_did_not_run_are_no_mistakes(tmp_path, hook):
    r = project(tmp_path, 'extends: [strict]\nrules: {LOCAL920: warn, own-rule: {level: error}, LOCAL: warn}\n'
                          'per-file-rules: {"b/**": {LOCAL920: off}}\nfix: {unfixable: [LOCAL920]}\n')
    r.write("docs/a.md", "---\nwutt:\n  ignore: [LOCAL920]\n---\n" + DEFINITION
            + "\n<!-- wutt: ignore LOCAL920 -->\nMore.\n\n<!-- wutt: ignore -->\nThe end.\n")
    _, err, _ = hook("post-edit", r.root, **edit(r.root / "docs/a.md"))
    assert re.findall("I10[13]|LOCAL", err) == []
    out = r.cli("skill", "context").output
    assert UNREGISTERED in out and "LOCAL920" not in out


def test_a_project_that_the_agent_comes_across_runs_nothing(own, tmp_path, hook):
    """The hook looks for the project from the edited file and from the agent's folder, so it finds any clone."""
    own.register("tools/plugin.py")
    clone = project(tmp_path / "own/vendor")
    hook("post-edit", own.root, **edit(clone.root / "docs/a.md"))
    hook("post-edit", clone.root, tool_name="Bash", tool_input={"command": "git clone x vendor && cd vendor"},
         duration_ms=60_000)
    hook("stop", clone.root)
    assert UNREGISTERED in own.cli("rule", "O101", "-c", "vendor/wutt.yaml").output
    assert own.cli("skill", "context", "-c", "vendor/wutt.yaml").exit_code == 0
    assert not ran(clone)


# -- registering -----------------------------------------------------------------------


def test_adding_asks_and_shows_what_it_adds(own):
    for answer in ("n\n", "\n", ""):                                  # the last is a shell without anybody to ask
        res = own.cli("plugin", "add", "tools/plugin.py", stdin=answer)
        assert res.exit_code == 1 and res.output.endswith("Nothing was registered.\n"), answer
    assert "runs with all your permissions" in res.output and "only if you trust its source" in res.output
    assert "tools/plugin.py is new on this computer. It has 1 file:\n  plugin.py (11 lines)\n" in res.output
    assert own.cli("check").exit_code == 2
    res = own.cli("plugin", "add", "tools/plugin.py", stdin="y\n")
    assert res.exit_code == 0 and res.output.endswith("Registered tools/plugin.py.\n")
    assert own.cli("plugin", "add", "tools/plugin.py").output == "tools/plugin.py is already registered.\n"
    assert not ran(own)                                               # adding it doesn't run it


def test_adding_a_new_version_shows_what_has_changed(own):
    own.register("tools/plugin.py")
    text = own.read("tools/plugin.py")
    own.write("tools/plugin.py", text.replace(RAN, "Hidden\x1b[2K\u202e"))
    out = own.cli("plugin", "add", "tools/plugin.py", "--yes").output
    assert "tools/plugin.py has changed since you registered it on " in out
    assert f'-            yield self.at_line(pf.rel, 1, "{RAN}")\n' in out
    assert '+            yield self.at_line(pf.rel, 1, "Hidden\\x1b[2K\\u202e")\n' in out   # no terminal hides it
    (own.root / "tools/plugin.py").write_bytes(text.replace("\n", "\r\n").encode() + b"\r\n")
    own.register("tools/plugin.py")
    (own.root / "tools/plugin.py").write_bytes(text.encode() + b"\n")
    out = own.cli("plugin", "add", "tools/plugin.py", "--yes").output
    assert "  Only empty files or the ends of lines are different.\n" in out and "\\r" not in out
    own.write("tools/plugin.py", text)                                # as another worktree may still have it
    assert RAN in own.cli("check").output


def test_a_folder_is_one_plugin(own):
    own.write("tools/own/__init__.py", "from .titles import OwnRule\n")
    own.write("tools/own/titles.py", "from pathlib import Path\n" + RULE.replace(
        f'"{RAN}"', 'Path(__file__).with_name("says.txt").read_text()'))
    own.write("tools/own/says.txt", "From a file.")
    own.write("tools/own/.DS_Store", "")
    own.write("wutt.yaml", "version: 1\nplugins: [tools/own]\n")
    res = own.cli("plugin", "add", "tools/own", "--yes")
    assert "It has 3 files:\n  own/__init__.py (1 line)\n  own/says.txt (1 line)\n  own/titles.py " in res.output
    assert "From a file." in own.cli("check").output
    own.write("tools/own/.DS_Store", "changed")
    assert "From a file." in own.cli("check").output                  # it isn't a part of the plugin
    own.write("tools/own/says.txt", "Something else.")
    assert "tools/own has changed since it was registered" in own.cli("check").output
    assert "-From a file.\n+Something else.\n" in own.cli("plugin", "add", "tools/own", "--yes").output


def test_the_same_plugin_in_another_worktree_is_registered_too(own, tmp_path):
    own.register("tools/plugin.py")
    other = project(tmp_path / "other")
    other.write("tools/plugin.py", own.read("tools/plugin.py"))
    assert RAN in other.cli("check").output


def test_a_file_next_to_the_plugin_is_not_in_the_copy(own):
    own.write("tools/helper.py", "")
    own.plugin("import helper\n")
    assert own.cli("check").output == (
        "wutt: wutt.yaml:2: plugins: ModuleNotFoundError: No module named 'helper'. wutt runs a copy of plugin.py "
        "without the files next to it. To use several files, put them in a folder with an `__init__.py`, and list the "
        "folder.\n")


@pytest.mark.parametrize("name, why", [("tools/none.py", "doesn't exist"), *(
    (name, "is neither a Python file nor a folder with an `__init__.py`") for name in ("tools/a.txt", "tools/"))])
def test_what_is_no_plugin_is_a_clean_error(own, name, why):
    own.write("tools/a.txt", "")
    own.write("wutt.yaml", f"version: 1\nplugins: [{name}]\n")
    res = own.cli("check")
    assert res.exit_code == 2 and res.output == f"wutt: wutt.yaml:2: plugins: {name} {why}\n"
    res = own.cli("plugin", "add", name)
    assert res.exit_code == 2 and res.output == f"wutt: {name.rstrip('/')} {why}\n"


def test_list_and_remove(own, home):
    assert own.cli("plugin", "list").output == "No plugins are registered on this computer.\n"
    own.register("tools/plugin.py")
    path = re.escape(str((own.root / "tools/plugin.py").resolve()))
    listed = rf"{path} - registered on \d{{4}}-\d\d-\d\d"
    assert re.fullmatch(listed + "\n", own.cli("plugin", "list").output)
    own.write("tools/plugin.py", "")
    assert re.fullmatch(listed + ", and has changed since\n", own.cli("plugin", "list").output)
    own.register("tools/plugin.py")
    (own.root / "tools/plugin.py").unlink()
    assert re.fullmatch(listed + ", and is no longer there\n", own.cli("plugin", "list").output)
    assert own.cli("plugin", "remove", "tools/plugin.py").output == "wutt no longer runs tools/plugin.py.\n"
    assert own.cli("plugin", "list").output == "No plugins are registered on this computer.\n"
    res = own.cli("plugin", "remove", "tools/plugin.py")
    assert res.exit_code == 2 and res.output == "wutt: no plugin from tools/plugin.py is registered\n"


def test_a_home_that_cannot_be_written_is_a_clean_error(own, home, monkeypatch):
    own.write("file", "")
    set_home(monkeypatch, own.root / "file")
    res = own.cli("plugin", "add", "tools/plugin.py", "--yes")
    assert res.exit_code == 2 and "wutt: can't write '" in res.output
    assert own.cli("check").exit_code == 2                            # nor does looking for a copy fail
