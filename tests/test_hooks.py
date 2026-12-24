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
