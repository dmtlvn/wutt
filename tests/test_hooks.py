"""What the Claude Code hooks say, and to whom: exit code 2 sends stderr to the agent, `systemMessage` reaches the
user, and stderr with exit code 0 reaches nobody."""

import json
import os
import re
import shutil
import subprocess
import sys
import sysconfig
from pathlib import Path

import pytest
from conftest import LONG, Repo

from wutt import files, hooks, watch
from wutt.agents import AGENTS, ANTIGRAVITY, CLAUDE, CODEX, MAX_SESSIONS

DEFINITION = f"The [tiler](def:tiler) {LONG}.\n"
BAD = "The [x](term:nope).\n"


@pytest.fixture
def hook(repo, capsys):
    def call(event, page=None, cwd=None, **data):
        data = {"cwd": str(cwd or repo.root), "session_id": "s1", **data}
        if page:
            data["tool_input"] = {"file_path": str(repo.root / page)}
        code = hooks.answer(CLAUDE, event, json.dumps(data))
        out = capsys.readouterr()
        return code, out.err, json.loads(out.out)["systemMessage"] if out.out else ""
    return call


def test_an_error_on_another_page_is_reported_in_a_clean_project(repo, hook):
    """An earlier version reported it only when the project already had errors."""
    repo.write("docs/a.md", "Nothing.\n")
    repo.write("docs/b.md", DEFINITION)
    assert hook("post-edit", "docs/a.md")[0] == 0
    repo.write("docs/a.md", DEFINITION)
    code, err, _ = hook("post-edit", "docs/a.md")
    assert code == 2 and "docs/b.md:1:6 error R102" in err


def test_errors_elsewhere_are_not_news_on_the_first_run(repo, hook):
    repo.write("docs/a.md", "Nothing.\n")
    repo.write("docs/b.md", "The [x](term:nope).\n")
    assert hook("post-edit", "docs/a.md")[0] == 0


def test_an_edit_outside_the_docs_runs_no_check(repo, hook, monkeypatch):
    repo.write("docs/b.md", "The [x](term:nope).\n")
    monkeypatch.setattr(hooks, "_check", lambda config: pytest.fail("a full check ran"))
    assert hook("post-edit", "src/main.py") == (0, "", "")
    assert hook("stop") == (0, "", "")        # and this session has nothing to answer for


def test_only_pages_and_terms_count_when_the_docs_folder_is_the_project(repo, hook, monkeypatch):
    """An earlier version checked everything after an edit of any file, and then held a session that only wrote code."""
    repo.write("wutt.yaml", "version: 1\ndocs: .\nglossary: terms\nexclude: [drafts/]\n")
    repo.write("terms/tiler.yaml", "name: tiler\nsummary: The part that cuts a layer into tiles.\n")
    repo.write("terms/README.md", "How we name things.\n")
    repo.write("a.md", "The [x](term:nope).\n")
    repo.write("venv/pyvenv.cfg", "")
    with monkeypatch.context() as m:
        m.setattr(hooks, "_check", lambda config: pytest.fail("a full check ran"))
        for other in ("src/main.py", "data.yaml", "terms/README.md", "drafts/b.md", ".github/c.md",
                      "node_modules/pkg/README.md", "venv/lib/README.md"):
            assert hook("post-edit", other) == (0, "", ""), other
        assert hook("stop") == (0, "", "")
    code, err, _ = hook("post-edit", "terms/tiler.yaml")
    assert code == 2 and "D102" in err and "R101" not in err    # the old error on the page isn't news
    assert hook("stop")[0] == 2
    assert hook("post-edit", "a.md")[0] == 2


def test_a_glossary_outside_the_docs_folder_counts(repo, hook):
    repo.write("wutt.yaml", "version: 1\nglossary: terms\n")
    repo.write("terms/tiler.yaml", "name: tiler\n")
    code, err, _ = hook("post-edit", "terms/tiler.yaml")
    assert code == 2 and "G101" in err


def test_stop_holds_only_the_session_that_edited_the_docs(repo, hook):
    repo.write("docs/a.md", "The [x](term:nope).\n")
    assert hook("post-edit", "docs/a.md")[0] == 2
    assert hook("stop", session_id="another") == (0, "", "")
    code, err, _ = hook("stop")
    assert code == 2 and "R101" in err
    assert hook("stop", session_id=None)[0] == 2          # no session ID: wutt can't tell, so it checks


def test_the_user_hears_when_wutt_lets_the_agent_stop(repo, hook):
    repo.write("docs/a.md", "The [x](term:nope).\n")
    hook("post-edit", "docs/a.md")
    assert hook("stop")[0] == 2
    code, err, told = hook("stop", stop_hook_active=True)
    assert (code, err) == (0, "") and "1 error remains" in told and "R101" in told


def test_a_broken_config_is_reported(repo, hook):
    repo.write("docs/a.md", "Text.\n")
    hook("post-edit", "docs/a.md")
    repo.write("wutt.yaml", "version: 1\nrules:\n  X999: error\n")
    for page in ("wutt.yaml", "docs/a.md"):
        code, err, _ = hook("post-edit", page)
        assert code == 2 and "wutt.yaml:3: 'X999' is not a rule" in err
    repo.write("wutt.yaml", "version: 1\nrules: [\n")
    assert hook("post-edit", "wutt.yaml")[0] == 2
    assert hook("post-edit", "src/main.py")[0] == 0       # not this edit's fault
    code, _, told = hook("stop")
    assert code == 0 and "couldn't check the docs: wutt.yaml:3: YAML error" in told


def test_the_user_hears_that_a_broken_config_was_left_behind(repo, hook):
    """Only the agent heard it, after its edit. If it didn't care, it finished without a word."""
    repo.write("wutt.yaml", "version: 1\nrulse: {}\n")
    assert hook("post-edit", "wutt.yaml")[0] == 2
    code, err, told = hook("stop")
    assert (code, err) == (0, "") and told.startswith("wutt couldn't check the docs: wutt.yaml:2: rulse: ")


@pytest.fixture
def links(repo):
    """A page that is the project's README, and a term entry from another folder."""
    repo.write("README.md", "Text.\n")
    repo.write("shared/tile_map.yaml", "name: tile map\nsummary: Where each tile lives.\n")
    try:
        (repo.root / "docs/readme.md").symlink_to(Path("../README.md"))   # Windows needs backslashes
        (repo.root / "docs/glossary/tile_map.yaml").symlink_to(Path("../../shared/tile_map.yaml"))
    except OSError:
        pytest.skip("this system doesn't let everybody make symlinks")


@pytest.mark.parametrize("edited", ["docs/readme.md", "README.md"])
def test_an_edit_of_a_symlinked_page_counts_wherever_it_is_made(repo, hook, links, edited):
    """The hook looked only at the place of the real file, which isn't in the docs."""
    repo.write("README.md", BAD)
    code, err, _ = hook("post-edit", edited)
    assert code == 2 and "docs/readme.md:1:6 error R101" in err
    assert hook("stop")[0] == 2


def test_an_edit_of_a_symlinked_term_entry_counts(repo, hook, links):
    repo.write("shared/tile_map.yaml", "name: tile map\n")
    code, err, _ = hook("post-edit", "shared/tile_map.yaml")
    assert code == 2 and "docs/glossary/tile_map.yaml:1:1 error G101" in err


def test_the_review_knows_what_a_symlinked_page_said_before(repo, hook, links, git):
    """Git keeps the target of a symlink, so the whole page looked new."""
    old = f"{DEFINITION}\n" + "Every word of this page was there before anybody edited anything in the project. " * 3
    repo.write("README.md", old)
    git("add", "."), git("commit", "-qm", "a", when=1_000_000)
    repo.write("README.md", old + "\nMore.\n")
    hook("post-edit", "docs/readme.md")
    assert hook("stop") == (0, "", "")


def test_an_edit_in_a_worktree_is_checked_there(repo, hook):
    tree = ".claude/worktrees/w1"
    repo.write(f"{tree}/wutt.yaml", "version: 1\n")
    repo.write(f"{tree}/docs/a.md", "The [x](term:nope).\n")
    assert hook("post-edit", f"{tree}/docs/a.md")[0] == 2
    code, err, _ = hook("stop")                           # the session still runs in the main checkout
    assert code == 2 and "docs/a.md:1" in err
    (repo.root / tree / "wutt.yaml").unlink()
    assert hook("stop")[0] == 0


def test_old_sessions_are_forgotten(repo, hook):
    repo.write("docs/a.md", "Text.\n")
    for i in range(MAX_SESSIONS + 5):
        repo.age_cache("sessions")
        hook("post-edit", "docs/a.md", session_id=f"s{i}")
    assert len(list((repo.root / ".wutt/cache/sessions").iterdir())) == MAX_SESSIONS
    assert files.recall(repo.root, "sessions", f"s{MAX_SESSIONS + 4}", dict[str, float])
    assert files.recall(repo.root, "sessions", "s0", dict[str, float]) is None


def test_sessions_that_edit_at_the_same_time_all_answer_for_it(repo, hook):
    """An earlier version kept all sessions in one file, so one hook could overwrite what another had just noted."""
    for i in range(8):
        repo.write(f"docs/p{i}.md", BAD)
    repo.cli("check")                                     # fills the word cache, so that the hooks start together
    running = []
    for i in range(8):
        data = {"cwd": str(repo.root), "session_id": f"s{i}", "tool_input": {"file_path": f"docs/p{i}.md"}}
        running.append(subprocess.Popen([sys.executable, "-m", "wutt", "hook", "claude", "--event", "post-edit"],
                                        stdin=subprocess.PIPE, stderr=subprocess.DEVNULL))
        running[-1].stdin.write(json.dumps(data).encode())
        running[-1].stdin.close()
    assert [p.wait() for p in running] == [2] * 8
    assert [hook("stop", session_id=f"s{i}")[0] for i in range(8)] == [2] * 8


def test_each_session_hears_of_the_skill_once(repo, hook):
    repo.write(".claude/skills/wutt/SKILL.md", "")
    for i in range(2):
        for session in ("s1", "s2"):
            repo.write("docs/a.md", f"The [x](term:nope{i}).\n")
            _, err, _ = hook("post-edit", "docs/a.md", session_id=session)
            assert ("load it before writing more" in err) == (i == 0), (i, session)


# -- when a rule or wutt itself fails -------------------------------------------------------


BROKEN_RULE = """
    from wutt.rules import Rule, rule

    @rule("LOCAL902", "broken-rule", "warn")
    class BrokenRule(Rule):
        \"\"\"Fails.\"\"\"

        def check(self, facts):
            yield from facts.no_such_thing
    """
FAILED = ("rule LOCAL902 broken-rule failed at tools/plugin.py:8: AttributeError: 'Facts' object has no attribute "
          "'no_such_thing'")


@pytest.fixture
def broken_rule(repo):
    repo.plugin(BROKEN_RULE)
    repo.write("docs/a.md", BAD)


def test_a_rule_that_fails_does_not_turn_the_hooks_off(repo, hook, broken_rule):
    """An earlier version ended with exit code 1, which neither the agent nor the user hears about."""
    code, err, _ = hook("post-edit", "docs/a.md")
    assert code == 2 and FAILED in err
    code, err, told = hook("stop")
    assert (code, err) == (0, "") and f"wutt couldn't check the docs: {FAILED}" in told


@pytest.mark.parametrize("agent, data", [
    (CLAUDE, {"tool_input": "x"}), (CODEX, {"tool_name": "apply_patch", "tool_input": ["x"]}),
    (ANTIGRAVITY, {"toolCall": "x"}), (ANTIGRAVITY, {"toolCall": {"name": "run_command", "args": "x"}}),
])
def test_an_agent_whose_input_has_changed_hears_that_nothing_was_checked(repo, capsys, agent, data):
    """The hook ended with a traceback and exit code 1, which neither the agent nor the user hears about."""
    data = json.dumps({"cwd": str(repo.root), "session_id": "s1", "conversationId": "s1", "result": "Done.", **data})
    said = []
    for event in ("pre-shell", "post-edit", "post-edit", "stop"):
        code = hooks.answer(agent, event, data)
        out = capsys.readouterr()
        said.append((code, out.err + out.out))
    quiet = (0, "{}\n" if agent is ANTIGRAVITY else "")
    assert said[0] == quiet                               # the command runs in any case
    code, report = said[1]
    assert code == (2 if agent is CLAUDE else 0)
    assert "wutt itself failed: AttributeError" in report and "So wutt didn't check this change" in report
    assert ("Done." in report) == (agent is ANTIGRAVITY)  # there, the report replaces the result of the tool
    assert said[2] == quiet                               # once is enough
    assert said[3][0] == 0 and "couldn't check the docs: wutt itself failed" in said[3][1]


def test_antigravity_can_stop_although_its_input_has_changed(repo, antigravity):
    changed = {"toolCall": "x"}
    assert "passes it on" in antigravity("stop", **changed)["reason"]
    assert antigravity("stop", continuationActive=True, **changed) == {"decision": ""}


def test_ids_may_be_numbers_and_the_folder_may_be_missing(repo, antigravity, monkeypatch):
    monkeypatch.chdir(repo.root)                          # an agent starts its hooks in the project
    repo.write("docs/a.md", BAD)
    odd = {"cwd": 3, "conversationId": 7, "rootConversationId": 7}
    assert "R101" in antigravity("post-edit", "docs/a.md", **odd)["overwriteResult"]
    assert "Fix them before finishing" in antigravity("stop", **odd)["reason"]
    assert antigravity("stop", **odd | {"conversationId": 8, "rootConversationId": 8}) == {"decision": ""}


def test_a_rule_of_one_project_does_not_run_in_another(tmp_path_factory, hook, codex):
    """An earlier version kept all rules in one place, so a patch that changed two projects ran them in both."""
    pages = []
    for name in ("one", "two"):
        r = Repo(tmp_path_factory.mktemp(name))
        r.write("wutt.yaml", "version: 1\nplugins: [tools/plugin.py]\n" if name == "one" else "version: 1\n")
        r.write("tools/plugin.py", """
            from wutt.rules import Rule, rule

            @rule("LOCAL906", "only-in-one", "error")
            class OnlyInOne(Rule):
                \"\"\"Reports every page.\"\"\"

                def check(self, facts):
                    for pf in facts.pages.values():
                        yield self.at_line(pf.rel, 1, "Seen.")
            """)
        r.register("tools/plugin.py")
        r.write("docs/glossary/tiler.yaml", "name: tiler\nsummary: The pass that splits tensors.\n")
        pages.append(r.write("docs/a.md", DEFINITION))
    for page, code in zip(pages, (2, 0), strict=True):    # one after the other in this process
        assert hook("post-edit", page)[0] == code
        page.write_text(page.read_text() + "\nMore.\n")
    _, said, _ = codex("post-edit", *(f"*** Update File: {p}" for p in pages))
    assert said.count("LOCAL906") == 1


def test_every_worktree_is_checked_with_its_own_rules(tmp_path_factory, hook, monkeypatch):
    """The rules of the second went missing if its plugin imported them, so the agent could finish with errors."""
    monkeypatch.setattr("sys.path", [*sys.path])
    home, other = (Repo(tmp_path_factory.mktemp(name)) for name in ("home", "other"))
    for r in (home, other):
        r.write("wutt.yaml", "version: 1\nplugins: [tools/own]\n")
        r.write("tools/own/__init__.py", """
            import sys
            from pathlib import Path
            sys.path.insert(0, str(Path(__file__).parent))
            import wutt_hook_rules
            """)
        r.write("tools/own/wutt_hook_rules.py", BROKEN_RULE.replace("LOCAL902", "LOCAL907").replace(
            "yield from facts.no_such_thing",
            "yield from (self.at_line(p.rel, 1, 'To do.') for p in facts.pages.values() if 'TODO' in p.page.source)"
            ).replace('"warn"', '"error"'))
        r.register("tools/own")
        r.write("docs/glossary/tiler.yaml", "name: tiler\nsummary: The pass that splits tensors.\n")
    hook("post-edit", home.write("docs/a.md", DEFINITION), cwd=home.root)
    code, err, _ = hook("post-edit", other.write("docs/a.md", DEFINITION + "TODO\n"), cwd=home.root)
    assert code == 2 and "LOCAL907" in err
    code, err, _ = hook("stop", cwd=home.root)
    assert code == 2 and "LOCAL907" in err


# -- when wutt can't write to its cache -----------------------------------------------------


@pytest.fixture
def no_cache(repo):
    """A file in the place of the folder, because Windows has no read-only folders."""
    repo.write(".wutt", "")


@pytest.mark.parametrize("agent", ["claude", "codex", "antigravity"])
def test_commands_are_left_alone_without_a_cache(repo, shell, no_cache, agent):
    """After every command, the agent heard that wutt had failed. Antigravity got no answer at all."""
    for _ in range(2):
        code, said = shell("ls", agent=AGENTS[agent])
        assert (code, said) == (0, "{}\n" if agent == "antigravity" else "")
    _, said = shell("echo", {"docs/a.md": BAD}, agent=AGENTS[agent])
    assert "R101" in said


def test_without_a_cache_the_user_hears_of_errors_and_nobody_is_held(repo, hook, no_cache):
    """wutt can't know then who made them, nor that it has held the agent before."""
    code, err, _ = hook("post-edit", repo.write("docs/a.md", BAD).relative_to(repo.root).as_posix())
    assert code == 2 and "R101" in err and "skill" not in err
    code, err, told = hook("stop")
    assert (code, err) == (0, "") and "R101" in told
    assert told.startswith("wutt can't write to .wutt/cache, so it doesn't know whether this session made the "
                           "following error and didn't hold the agent.")
    repo.write("docs/a.md", DEFINITION)
    assert hook("stop") == (0, "", "")


def test_a_project_without_a_cache_holds_an_agent_once(tmp_path_factory, repo, hook):
    """The session runs in one project, and wutt can't remember in the other one that it has held the agent."""
    other = Repo(tmp_path_factory.mktemp("other"))
    other.write("wutt.yaml", "version: 1\n")
    other.write(".wutt", "")
    other.write("docs/glossary/tiler.yaml", "name: tiler\nsummary: The pass that splits tensors.\n")
    hook("post-edit", other.write("docs/a.md", BAD))
    assert hook("stop")[0] == 2
    code, _, told = hook("stop", stop_hook_active=True)
    assert code == 0 and "wutt let the agent stop" in told


def test_antigravity_can_stop_without_a_cache(repo, antigravity, no_cache):
    repo.write("docs/a.md", BAD)
    said = antigravity("stop", terminationReason="NO_TOOL_CALL")
    assert said["decision"] == "continue" and "can't write to .wutt/cache" in said["reason"]
    assert antigravity("stop", terminationReason="NO_TOOL_CALL", continuationActive=True) == {"decision": ""}


def test_a_rule_that_fails_is_no_error_in_the_docs(repo, broken_rule):
    for args in (["check"], ["check", "--fix"], ["check", "-f", "json"]):
        res = repo.cli(*args)
        assert res.exit_code == 2 and res.output == f"wutt: {FAILED}\n", args


@pytest.mark.parametrize("agent", ["claude", "codex", "antigravity"])
def test_a_bug_in_wutt_is_reported_but_holds_nobody(repo, capsys, monkeypatch, agent):
    def fail(*args, **options):
        raise RuntimeError("boom")
    monkeypatch.setattr(hooks, "load", fail)
    page = str(repo.write("docs/a.md", BAD))
    data = {"cwd": str(repo.root), "session_id": "s1", "conversationId": "s1", "tool_name": "apply_patch",
            "tool_input": {"file_path": page, "command": f"*** Update File: {page}"},
            "toolCall": {"name": "edit_file", "args": {"Path": page}}, "result": "Done."}
    for expected in (True, False):                        # once is enough, because the agent can't repair wutt
        hooks.answer(AGENTS[agent], "post-edit", json.dumps(data))
        out = capsys.readouterr()
        assert ("wutt itself failed: RuntimeError: boom" in out.err + out.out) == expected
    code = hooks.answer(AGENTS[agent], "stop", json.dumps(data))
    out = capsys.readouterr()
    assert code == 0 and "wutt itself failed: RuntimeError: boom" in out.out


def test_a_hook_that_cannot_even_answer_holds_nobody(repo, monkeypatch):
    monkeypatch.setattr(hooks, "answer", lambda *args: 1 / 0)
    res = repo.cli("hook", "claude", "--event", "stop", stdin="{}")
    assert res.exit_code == 1 and "ZeroDivisionError" in res.output


# -- shell commands (ADR 0023) ------------------------------------------------------------


@pytest.fixture
def shell(repo, capsys, monkeypatch):
    """Run a "command" that takes 10 seconds and changes files, then the hook after it. Time passes only here."""
    clock = {"now": 1_000_000.0}
    changed = {}                                          # when each file or folder changed

    def path_time(path):
        return changed.get(path.resolve(), 0.0)

    monkeypatch.setattr(watch, "changed_at", path_time)
    monkeypatch.setattr(watch, "now", lambda: clock["now"])

    def touch(*paths):
        for p in paths:
            changed[(repo.root / p).resolve()] = changed[(repo.root / p).resolve().parent] = clock["now"]

    def write(path, text):                                # somebody writes a file, and a minute passes
        repo.write(path, text)
        touch(path)
        clock["now"] += 60

    def call(command, files=(), session="s1", agent=CLAUDE, failed=False, during=lambda: None, **data):
        clock["now"] += 60                                # the agent thinks, and starts the command
        data = {"cwd": str(repo.root), "session_id": session, "tool_name": "Bash", "tool_use_id": f"t{clock['now']}",
                "tool_input": {"command": command}, **data}
        if agent is ANTIGRAVITY:
            data = {"cwd": data["cwd"], "conversationId": session, "result": "Command exited with code 0.\n",
                    "toolCall": {"id": data["tool_use_id"], "name": "run_command", "args": {"CommandLine": command}}}
        if agent is not CLAUDE:
            assert hooks.answer(agent, "pre-shell", json.dumps(data)) == 0
            assert capsys.readouterr().out == ("{}\n" if agent is ANTIGRAVITY else "")
        clock["now"] += 5
        for path, text in dict(files).items():
            if text is None:
                (repo.root / path).unlink()
            else:
                repo.write(path, text)
            touch(path)
        during()
        clock["now"] += 5
        if agent is CLAUDE:
            data |= {"duration_ms": 10_000, "hook_event_name": "PostToolUseFailure" if failed else "PostToolUse"}
        code = hooks.answer(agent, "post-edit", json.dumps(data))
        out = capsys.readouterr()
        return code, out.err + out.out
    call.write, call.touch, call.clock = write, touch, clock
    return call



@pytest.mark.parametrize("agent", [CLAUDE, CODEX, ANTIGRAVITY])
def test_a_page_that_a_shell_command_changed_is_checked(repo, hook, shell, agent):
    shell.write("docs/a.md", "Text.\n")
    code, said = shell("echo ... >> docs/a.md", {"docs/a.md": BAD}, agent=agent)
    assert code == (2 if agent is CLAUDE else 0) and "docs/a.md:1:6 error R101" in said
    assert hook("stop")[0] == 2
    quiet = "{}\n" if agent is ANTIGRAVITY else ""
    assert shell("ls", agent=agent) == (0, quiet)         # and it hears of each problem once


def test_a_failing_command_may_have_changed_a_page(repo, shell):
    """`echo ... >> page.md && wutt check` fails because of what it wrote."""
    code, said = shell("echo ... >> docs/a.md && wutt check", {"docs/a.md": BAD}, failed=True)
    assert code == 2 and "R101" in said


def test_a_command_that_leaves_the_docs_alone_runs_no_check(repo, hook, shell, monkeypatch):
    shell.write("docs/a.md", BAD)
    monkeypatch.setattr(hooks, "_check", lambda config: pytest.fail("a full check ran"))
    assert shell("pytest", {"src/main.py": "x = 1\n", "docs/diagram.svg": "<svg/>\n"}) == (0, "")
    assert hook("stop") == (0, "", "")


def test_what_a_person_saves_between_commands_is_not_the_agents_doing(repo, hook, shell):
    shell("ls")
    shell.write("docs/a.md", BAD)
    assert shell("pytest", {"src/main.py": "x = 1\n"}) == (0, "")
    assert hook("stop") == (0, "", "")


def test_an_edit_by_another_session_is_not_this_ones(repo, hook, shell):
    """The other session edits a page while a long command of this one runs."""
    repo.write("docs/a.md", "Text.\n")
    shell("ls")

    def other():
        repo.write("docs/a.md", BAD)
        shell.touch("docs/a.md")
        assert hook("post-edit", "docs/a.md", session_id="other")[0] == 2
    assert shell("sleep 10", during=other) == (0, "")
    assert hook("stop") == (0, "", "") and hook("stop", session_id="other")[0] == 2


def test_an_edit_just_before_a_command_is_reported_once(repo, hook, shell):
    repo.write("docs/a.md", BAD)
    shell.touch("docs/a.md")
    assert hook("post-edit", "docs/a.md")[0] == 2
    shell.clock["now"] -= 59                              # the command starts a second later
    assert shell("ls") == (0, "")


def test_deleted_and_moved_pages_count(repo, hook, shell):
    shell.write("docs/b.md", DEFINITION)
    shell.write("docs/c.md", "---\nwutt:\n  requires: [b.md]\n---\nText.\n")
    assert hook("post-edit", "docs/c.md")[0] == 0         # so wutt knows that there were no errors
    assert shell("ls") == (0, "")
    code, said = shell("mv docs/b.md docs/d.md", {"docs/b.md": None, "docs/d.md": DEFINITION})
    assert code == 2 and "docs/c.md:3" in said and "O106" in said
    shell("git mv docs/d.md docs/b.md", {"docs/d.md": None, "docs/b.md": DEFINITION})
    assert hook("stop")[0] == 0
    code, said = shell("rm docs/b.md", {"docs/b.md": None})
    assert code == 2 and "docs/c.md:3" in said


def test_terms_and_the_config_count_too(repo, hook, shell):
    shell.write("docs/a.md", "Text.\n")
    code, said = shell("cat > docs/glossary/tiler.yaml", {"docs/glossary/tiler.yaml": "name: tiler\n"})
    assert code == 2 and "G101" in said
    code, said = shell("echo >> wutt.yaml", {"wutt.yaml": "version: 1\nrules: [\n"})
    assert code == 2 and "wutt.yaml:3: YAML error" in said
    assert shell("ls") == (0, "")                         # not this command's fault


def test_what_git_brings_in_is_not_the_agents_writing(repo, hook, shell, git):
    shell.write("docs/a.md", "Text.\n")
    git("add", "-A")
    git("commit", "-qm", "one")
    git("switch", "-qc", "other")
    repo.write("docs/a.md", BAD)
    git("commit", "-qam", "two")
    git("switch", "-q", "main")
    shell("ls")
    git("switch", "-q", "other")
    assert shell("git switch other", {"docs/a.md": BAD}) == (0, "")
    assert hook("stop") == (0, "", "")
    # A page that differs from the last commit is the agent's, also after such a command.
    code, said = shell("git switch -c new && echo ... >> docs/b.md", {"docs/b.md": BAD})
    assert code == 2 and "docs/b.md" in said and "docs/a.md" not in said


def test_a_page_written_and_committed_at_once_counts(repo, shell, git):
    git("add", "-A")
    git("commit", "-qm", "one")
    repo.write("docs/a.md", BAD)
    git("add", "-A")
    git("commit", "-qm", "merge the pages")
    code, said = shell("echo ... > docs/a.md && git add -A && git commit -m 'merge the pages'", {"docs/a.md": BAD})
    assert code == 2 and "R101" in said


@pytest.mark.parametrize("command, brings", [
    ("git pull", True), ("git -C ../x --no-pager checkout main", True), ("cd docs; git stash pop", True),
    ("gh pr checkout 12", True), ("git -c user.name=me rebase main", True), ("git commit -m 'merge it'", False),
    ("git status", False), ("legit pull", False), ("git log --grep pull", False), ("git add merge", False)])
def test_commands_that_bring_in_files(command, brings):
    assert bool(watch.BRINGS_FILES.search(command)) == brings


def test_a_glossary_outside_the_project_folder_is_left_alone(repo, shell):
    """As after an edit, where wutt finds the project from the file."""
    project = repo.root / "project"
    repo.write("project/wutt.yaml", "version: 1\nglossary: ../terms\n")
    repo.write("project/docs/a.md", "Text.\n")
    shell.write("terms/tiler.yaml", "name: tiler\nsummary: The part that cuts a layer into tiles.\n")
    code, said = shell("echo", {"terms/tiler.yaml": "name: tiler\n", "project/docs/a.md": BAD}, cwd=str(project))
    assert code == 2 and "docs/a.md:1" in said


def test_with_the_real_clock(repo, hook):
    """The other tests set the time. This one reads it from the files, which are a moment old, or moved here."""
    ran = {"tool_name": "Bash", "duration_ms": 50, "tool_input": {"command": "echo ... > docs/a.md"}}
    repo.write("docs/a.md", BAD)
    code, err, _ = hook("post-edit", **ran)
    assert code == 2 and "docs/a.md" in err
    assert hook("post-edit", **ran) == (0, "", "")
    if os.name != "nt":                                   # Windows doesn't say when a file was moved
        old = repo.write("elsewhere.md", BAD)
        os.utime(old, (1, 1))
        old.rename(repo.root / "docs/moved.md")
        code, err, _ = hook("post-edit", **ran)
        assert code == 2 and "docs/moved.md" in err


def test_without_a_start_wutt_assumes_a_short_command(repo, shell):
    shell.write("docs/a.md", BAD)
    data = {"cwd": str(repo.root), "session_id": "s1", "tool_name": "Bash", "tool_input": {"command": "x"}}
    assert hooks.answer(CODEX, "post-edit", json.dumps(data)) == 0
    assert not (repo.root / ".wutt/cache/sessions").exists()


@pytest.mark.parametrize("agent", [CODEX, ANTIGRAVITY])
def test_a_page_that_changed_at_the_start_of_a_long_command_is_checked(repo, shell, agent):
    """These agents don't say how long a command ran. Only the hook before it knows that this one took over a minute."""
    def a_minute():
        shell.clock["now"] += 60
    _, said = shell("echo ... > docs/a.md && pytest", {"docs/a.md": BAD}, agent=agent, during=a_minute)
    assert "docs/a.md:1:6 error R101" in said


def test_a_shell_command_in_a_worktree_this_session_knows(repo, hook, shell):
    tree = ".claude/worktrees/w1"
    repo.write(f"{tree}/wutt.yaml", "version: 1\n")
    repo.write(f"{tree}/docs/a.md", "Text.\n")
    assert hook("post-edit", f"{tree}/docs/a.md")[0] == 0
    code, said = shell(f"echo ... >> {tree}/docs/a.md", {f"{tree}/docs/a.md": BAD})
    assert code == 2 and "docs/a.md:1" in said


# -- Codex -------------------------------------------------------------------------------


def patch(*changes):
    """What Codex sends after an edit: the whole patch, which may change several files."""
    return "\n".join(["*** Begin Patch", *changes, "*** End Patch", ""])


@pytest.fixture
def codex(repo, capsys):
    def call(event, *changes, tool="apply_patch", **data):
        data = {"cwd": str(repo.root), "session_id": "s1", **data}
        if changes:
            data |= {"tool_name": tool, "tool_input": {"command": patch(*changes)}}
        code = hooks.answer(CODEX, event, json.dumps(data))
        out = capsys.readouterr()
        said = json.loads(out.out) if out.out else {}
        context = said.get("hookSpecificOutput", {}).get("additionalContext", "")
        return code, context or out.err, said.get("systemMessage", "")
    return call


def test_codex_hears_about_every_file_in_a_patch(repo, codex):
    repo.write("docs/a.md", "The [x](term:nope).\n")
    repo.write("docs/new.md", "The [y](term:nada).\n")
    code, said, _ = codex("post-edit", "*** Update File: docs/a.md", "@@", "-Old.", "+The [x](term:nope).",
                          "*** Add File: docs/new.md", "+The [y](term:nada).", "*** Update File: src/main.py", "@@")
    assert code == 0            # with 2, Codex would replace the result of the edit with the report
    assert "docs/a.md:1:6 error R101" in said and "docs/new.md:1:6 error R101" in said


def test_codex_moves_and_deletions_count(repo, codex):
    repo.write("docs/b.md", DEFINITION)
    repo.write("docs/c.md", "---\nwutt:\n  requires: [b.md]\n---\nText.\n")
    assert codex("post-edit", "*** Update File: docs/c.md", "@@")[1] == ""
    (repo.root / "docs/b.md").rename(repo.root / "docs/moved.md")
    _, said, _ = codex("post-edit", "*** Update File: docs/b.md", "*** Move to: docs/moved.md")
    assert "docs/c.md:3" in said and "O106" in said
    (repo.root / "docs/moved.md").unlink()
    repo.write("docs/c.md", "The [tiler](term:tiler).\n")
    codex("post-edit", "*** Update File: docs/c.md", "@@")
    assert codex("stop")[0] == 0


def test_codex_stop_works_like_claude_code(repo, codex):
    repo.write("docs/a.md", "The [x](term:nope).\n")
    assert codex("stop") == (0, "", "")                    # this session hasn't touched the docs
    codex("post-edit", "*** Add File: docs/a.md", "+The [x](term:nope).")
    code, said, _ = codex("stop", stop_hook_active=False)
    assert code == 2 and "R101" in said
    code, said, told = codex("stop", stop_hook_active=True)
    assert (code, said) == (0, "") and "1 error remains" in told


def test_codex_input_that_is_no_patch(repo, codex):
    repo.write("docs/a.md", "The [x](term:nope).\n")
    assert codex("post-edit", tool_input=None) == (0, "", "")
    assert codex("post-edit", "*** Update File: src/main.py", "@@") == (0, "", "")
    assert hooks.answer(CODEX, "post-edit", "not json") == 0


def test_codex_hears_about_a_broken_config(repo, codex):
    repo.write("wutt.yaml", "version: 1\nrules: [\n")
    code, said, _ = codex("post-edit", "*** Update File: wutt.yaml", "@@")
    assert code == 0 and "wutt.yaml:3: YAML error" in said


def test_each_agent_hears_of_its_own_copy_of_the_skill(repo, codex, hook):
    repo.write("docs/a.md", "The [x](term:nope).\n")
    repo.cli("skill", "install", "--dir", ".agents/skills")
    assert "the wutt skill" in codex("post-edit", "*** Update File: docs/a.md")[1]
    assert "the wutt skill" not in codex("post-edit", "*** Update File: docs/a.md")[1]
    assert "the wutt skill" not in hook("post-edit", "docs/a.md", session_id="claude")[1]


# -- Antigravity (ADR 0039): everything is JSON on stdout, and only the tool's result reaches the agent ------


@pytest.fixture
def antigravity(repo, capsys):
    def call(event, page=None, tool="edit_file", **data):
        data = {"cwd": str(repo.root), "conversationId": "c1", "rootConversationId": "c1", **data}
        if page:
            data["toolCall"] = {"id": "t1", "name": tool, "args": {"Path": str(repo.root / page), "Target": "x"}}
        assert hooks.answer(ANTIGRAVITY, event, json.dumps(data)) == 0         # it ignores the answer of a hook that fails
        out = capsys.readouterr()
        assert out.err == ""
        return json.loads(out.out)
    return call


def test_antigravity_gets_the_report_after_the_result_of_the_edit(repo, antigravity):
    repo.write("docs/a.md", BAD)
    said = antigravity("post-edit", "docs/a.md", result="Made 1 replacement.\n")
    assert list(said) == ["overwriteResult"]                           # any other key would make the answer invalid
    assert said["overwriteResult"].startswith("Made 1 replacement.\n\n") and "R101" in said["overwriteResult"]
    assert antigravity("post-edit", "docs/a.md", tool="write_file")["overwriteResult"].startswith("docs/a.md:1:6")


def test_antigravity_keeps_a_result_that_wutt_has_nothing_to_add_to(repo, antigravity):
    repo.write("docs/a.md", BAD)
    assert antigravity("post-edit", "src/main.py", result="Made 1 replacement.") == {}
    assert antigravity("post-edit", "docs/a.md", error="target content not found in the file", result="") == {}
    assert antigravity("post-edit", toolCall=None) == {}
    assert antigravity("stop") == {"decision": ""}                     # so far, it hasn't touched the docs


def test_antigravity_is_held_and_passes_on_what_the_user_should_hear(repo, antigravity):
    repo.write("docs/a.md", BAD)
    antigravity("post-edit", "docs/a.md")
    held = antigravity("stop", continuationActive=False, terminationReason="NO_TOOL_CALL")
    assert held["decision"] == "continue" and "Fix them before finishing" in held["reason"]
    told = antigravity("stop", continuationActive=True)
    assert told["decision"] == "continue" and "1 error remains" in told["reason"] and "passes it on" in told["reason"]
    assert antigravity("stop", continuationActive=True) == {"decision": ""}
    assert antigravity("stop", continuationActive=False)["decision"] == "continue"     # the user asked for more


def test_antigravity_without_a_conversation_id_can_stop(repo, antigravity):
    """wutt used to look for what it had said under another key than it stored it, and held the agent forever."""
    repo.write("docs/a.md", BAD)
    nameless = {"conversationId": None, "rootConversationId": None}
    assert "Fix them before finishing" in antigravity("stop", continuationActive=False, **nameless)["reason"]
    assert "passes it on" in antigravity("stop", continuationActive=True, **nameless)["reason"]
    assert antigravity("stop", continuationActive=True, **nameless) == {"decision": ""}


def test_antigravity_may_always_be_stopped_from_outside(repo, antigravity):
    repo.write("docs/a.md", BAD)
    antigravity("post-edit", "docs/a.md")
    for reason in ("USER_CANCELED", "ERROR", "MAX_INVOCATIONS"):
        assert antigravity("stop", terminationReason=reason) == {"decision": ""}
    assert antigravity("stop", terminationReason="NO_TOOL_CALL")["decision"] == "continue"


def test_antigravity_answers_for_its_subagents(repo, antigravity):
    repo.write("docs/a.md", BAD)
    assert "R101" in antigravity("post-edit", "docs/a.md", conversationId="sub")["overwriteResult"]
    assert antigravity("stop", conversationId="sub") == {"decision": ""}
    assert antigravity("stop")["decision"] == "continue"


def test_antigravity_without_a_folder_of_its_own(repo, antigravity, monkeypatch):
    repo.write("docs/a.md", BAD)
    folder = {"cwd": "", "workspacePaths": [str(repo.root)]}
    assert "R101" in antigravity("post-edit", "docs/a.md", **folder)["overwriteResult"]
    assert antigravity("stop", **folder)["decision"] == "continue"
    hooks_folder = {"cwd": "", "workspacePaths": []}                   # then the project is where hooks.json is
    (repo.root / ".agents").mkdir()
    monkeypatch.chdir(repo.root / ".agents")
    assert antigravity("stop", **hooks_folder)["decision"] == "continue"


# -- the commands that `wutt init` installs -------------------------------------------------


# What each agent tells its hooks after it has written docs/a.md
WROTE = {
    "claude": {"session_id": "s1", "tool_name": "Write", "tool_input": {"file_path": "docs/a.md"}},
    "codex": {"session_id": "s1", "tool_name": "apply_patch",
              "tool_input": {"command": patch("*** Add File: docs/a.md", f"+{BAD}")}},
    "antigravity": {"conversationId": "s1", "toolCall": {"name": "write_file", "args": {"Path": "docs/a.md"}}}}


@pytest.mark.parametrize("agent, after_edit, at_stop", [
    ("claude", (2, "wutt: the wutt skill explains "), (2, "wutt: the docs have 1 error ")),   # `init` installs it, too
    ("codex", (0, '{"hookSpecificOutput": '), (2, "wutt: the docs have 1 error ")),
    ("antigravity", (0, '{"overwriteResult": '), (0, '{"decision": "continue", ')),
])
def test_the_installed_hooks_answer_their_agent(repo, agent, after_edit, at_stop):
    """Runs the commands from the agent's settings as the agent does. The other tests call the functions behind them."""
    assert repo.cli("init", "--agent", agent, "--command", "wutt").exit_code == 0
    installed = re.findall(r'"command": "(wutt hook .* --event ([\w-]+))"', repo.read(AGENTS[agent].settings_file))
    commands = {event: command for command, event in installed}
    env = {**os.environ, "PATH": os.pathsep.join([sysconfig.get_path("scripts"), os.environ["PATH"]])}

    def run(event, **data):
        done = subprocess.run(commands[event], shell=True, cwd=repo.root, env=env, check=False, capture_output=True,
                              input=json.dumps({"cwd": str(repo.root), **data}), encoding="utf-8")
        return done.returncode, done.stderr + done.stdout

    if agent != "claude":                                 # Claude Code says how long a command ran
        assert run("pre-shell") == (0, "{}\n" if agent == "antigravity" else "")
    repo.write("docs/a.md", BAD)
    for (code, said), (expected, start) in ((run("post-edit", **WROTE[agent]), after_edit),
                                           (run("stop", **WROTE[agent]), at_stop)):
        assert code == expected and said.startswith(start) and "docs/a.md:1:6 error R101 " in said



@pytest.mark.parametrize("agent", ["claude", "codex", "antigravity"])
def test_the_installed_hooks_survive_the_names_of_folders(tmp_path, monkeypatch, agent):
    """The names went into the command as they were, so a space broke it, and `$(...)` in one ran as a command."""
    if agent == "claude" and os.name == "nt":
        pytest.skip("Claude Code runs hooks in Git Bash there")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    repo = Repo(tmp_path / "it's $(touch hit) `touch hit`")
    scripts = repo.root / "my tools" / ("Scripts" if os.name == "nt" else "bin")
    scripts.mkdir(parents=True)
    shutil.copy(shutil.which("wutt", path=sysconfig.get_path("scripts")) or "", scripts)
    monkeypatch.setattr(sys, "executable", str(scripts.resolve() / "python"))
    for _ in range(2):                                    # the second time, `init` has to find its own hooks
        assert repo.cli("init", "--agent", agent).exit_code == 0
    monkeypatch.undo()
    settings = json.loads(repo.read(AGENTS[agent].settings_file))
    events = settings["wutt" if agent == "antigravity" else "hooks"]
    (entry,) = events["PostToolUse"]
    command = entry["hooks"][0]["command"]
    assert "my tools" in command
    repo.write("docs/a.md", BAD)
    done = subprocess.run(command, shell=True, cwd=repo.root / (".agents" if agent == "antigravity" else "."),
                          env={**os.environ, "CLAUDE_PROJECT_DIR": str(repo.root)}, check=False, capture_output=True,
                          encoding="utf-8", input=json.dumps({"cwd": str(repo.root), **WROTE[agent]}))
    assert "docs/a.md:1:6 error R101 " in done.stderr + done.stdout, done
    assert not list(tmp_path.rglob("hit"))

# -- the review before the agent stops (ADR 0024) -----------------------------------------

PROSE = "The compiler cuts every layer into pieces, sends each piece through the outer envelope, and collects the "\
        "results in the staging shelf before the next layer starts its own round.\n"


def test_an_agent_that_wrote_text_is_asked_once_to_review_it(repo, hook):
    repo.write("docs/a.md", PROSE)
    assert hook("post-edit", "docs/a.md")[0] == 0
    code, err, _ = hook("stop", stop_hook_active=False)
    assert code == 2 and "docs/a.md" in err and "wutt term new" in err and "[name](def:ID)" in err
    repo.write("docs/a.md", PROSE + PROSE.replace("outer envelope", "first and last line"))   # it does as asked
    hook("post-edit", "docs/a.md")
    assert hook("stop", stop_hook_active=True) == (0, "", "")
    assert hook("stop", stop_hook_active=False) == (0, "", "")      # the next turn didn't touch the docs


def test_later_text_in_the_same_session_is_reviewed_too(repo, hook):
    repo.write("docs/a.md", PROSE)
    hook("post-edit", "docs/a.md")
    assert hook("stop")[0] == 2 and hook("stop", stop_hook_active=True)[0] == 0
    repo.write("docs/a.md", PROSE + "One more line.\n")
    hook("post-edit", "docs/a.md")
    assert hook("stop")[0] == 0
    repo.write("docs/b.md", PROSE)
    hook("post-edit", "docs/b.md")
    code, err, _ = hook("stop")
    assert code == 2 and "docs/b.md" in err and "docs/a.md" not in err


def test_errors_come_before_the_review(repo, hook):
    repo.write("docs/a.md", PROSE + BAD)
    hook("post-edit", "docs/a.md")
    code, err, _ = hook("stop")
    assert code == 2 and "R101" in err and "newcomer" not in err
    assert "1 error remains" in hook("stop", stop_hook_active=True)[2]     # it gives up, and isn't asked on top
    repo.write("docs/a.md", PROSE)
    hook("post-edit", "docs/a.md")
    assert "newcomer" in hook("stop", stop_hook_active=True)[1]            # asked, although an error held it before
    assert hook("stop", stop_hook_active=True) == (0, "", "")


def test_an_interrupted_review_is_asked_again(repo, hook):
    repo.write("docs/a.md", PROSE)
    hook("post-edit", "docs/a.md")
    assert hook("stop")[0] == 2
    assert hook("stop", stop_hook_active=False)[0] == 2      # the user broke in, so this is another turn


@pytest.mark.parametrize("before, after", [
    (PROSE, PROSE.replace("cuts", "splits")),                                                      # a typo
    (PROSE + "\nThe shelf.\n", "The shelf.\n\n" + PROSE),                                          # moved text
    (PROSE, PROSE.replace("compiler", "[compiler](https://example.com/a/very/long/link/to/some/other/page)")),
    (PROSE, PROSE + "\n```sh\n" + "run the tool with many options and then some more\n" * 5 + "```\n"),
    (PROSE, "---\nwutt:\n  requires: [b.md]\n---\n" + PROSE),
    (PROSE, PROSE + "\n<!-- " + "a note that no reader sees " * 6 + "-->\n"),
])
def test_small_edits_and_edits_of_anything_but_text_need_no_review(repo, hook, git, before, after):
    repo.write("docs/b.md", "Text.\n")
    repo.write("docs/a.md", before)
    git("add", "-A")
    git("commit", "-qm", "one")
    (repo.root / "docs/a.md").write_text(after, encoding="utf-8")
    assert hook("post-edit", "docs/a.md")[0] == 0
    assert hook("stop") == (0, "", "")
    repo.write("docs/a.md", after + "\n" + PROSE)
    hook("post-edit", "docs/a.md")
    assert hook("stop")[0] == 2


def test_a_moved_page_needs_no_review(repo, hook, shell, git):
    shell.write("docs/a.md", PROSE)
    git("add", "-A")
    git("commit", "-qm", "one", when=shell.clock["now"])
    shell("ls")
    assert shell("git mv docs/a.md docs/b.md", {"docs/a.md": None, "docs/b.md": PROSE}) == (0, "")
    assert hook("stop") == (0, "", "")


def test_text_committed_by_the_command_that_wrote_it_is_new(repo, hook, shell, git):
    shell.write("docs/a.md", "Text.\n")
    git("add", "-A")
    git("commit", "-qm", "one", when=shell.clock["now"])

    def commit():
        git("commit", "-qam", "two", when=shell.clock["now"])
    shell("echo ... > docs/a.md && git commit -am two", {"docs/a.md": PROSE}, during=commit)
    assert hook("stop")[0] == 2


def test_terms_and_code_need_no_review(repo, hook):
    repo.write("docs/glossary/shelf.yaml", f"name: shelf\nsummary: {PROSE}")
    hook("post-edit", "docs/glossary/shelf.yaml")
    hook("post-edit", "src/main.py")
    assert hook("stop") == (0, "", "")


def test_the_review_can_be_turned_off(repo, hook):
    repo.write("docs/a.md", PROSE)
    hook("post-edit", "docs/a.md")
    data = json.dumps({"cwd": str(repo.root), "session_id": "s1"})
    assert repo.cli("hook", "claude", "--event", "stop", "--no-review", stdin=data).exit_code == 0
    assert repo.cli("hook", "claude", "--event", "stop", stdin=data).exit_code == 2


def test_codex_is_asked_too(repo, codex):
    repo.write("docs/a.md", PROSE)
    codex("post-edit", "*** Add File: docs/a.md", "+...")
    code, said, _ = codex("stop", stop_hook_active=False)
    assert code == 2 and "docs/a.md" in said
    assert codex("stop", stop_hook_active=True) == (0, "", "")


def test_antigravity_is_asked_too(repo, antigravity):
    repo.write("docs/a.md", PROSE)
    antigravity("post-edit", "docs/a.md", tool="write_file")
    asked = antigravity("stop", continuationActive=False)
    assert asked["decision"] == "continue" and "docs/a.md" in asked["reason"]
    assert antigravity("stop", continuationActive=True) == {"decision": ""}
