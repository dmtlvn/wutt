"""What the Claude Code hooks say, and to whom: exit code 2 sends stderr to the agent, `systemMessage` reaches the
user, and stderr with exit code 0 reaches nobody."""

import json

import pytest
from conftest import LONG

from wutt import hooks

DEFINITION = f"The [tiler](def:tiler) {LONG}.\n"


@pytest.fixture
def hook(repo, capsys):
    def call(event, page=None, cwd=None, **data):
        data = {"cwd": str(cwd or repo.root), "session_id": "s1", **data}
        if page:
            data["tool_input"] = {"file_path": str(repo.root / page)}
        code = hooks.claude(event, json.dumps(data))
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
    for i in range(hooks.SESSIONS + 5):
        hook("post-edit", "docs/a.md", session_id=f"s{i}")
    sessions = json.loads(repo.read(".wutt/cache/sessions.json"))
    assert len(sessions) == hooks.SESSIONS and f"s{hooks.SESSIONS + 4}" in sessions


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
        code = hooks.codex(event, json.dumps(data))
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
    assert codex("post-edit", tool_name="Bash", tool_input={"command": "ls docs/a.md"}) == (0, "", "")
    assert codex("post-edit", tool_input=None) == (0, "", "")
    assert codex("post-edit", "*** Update File: src/main.py", "@@") == (0, "", "")
    assert hooks.codex("post-edit", "not json") == 0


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
