"""Reading and writing the user's files: encodings, line endings, links on disk, and what wutt must never touch."""

import codecs
import json
import os
import pickle
from pathlib import Path

import pytest
from conftest import LONG, Repo

from wutt import files, render, words
from wutt.config import ConfigError
from wutt.files import recall, remember


def test_read_and_write_keep_line_endings_and_the_byte_order_mark(tmp_path):
    path = tmp_path / "a.md"
    for raw in (b"one\ntwo\n", b"one\r\ntwo\r\n", b"\xef\xbb\xbfone\r\ntwo\r\n", b"no newline", b""):
        path.write_bytes(raw)
        text = files.read(path)
        assert "\r" not in text and "\ufeff" not in text
        files.write(path, text)
        assert path.read_bytes() == raw
    files.write(tmp_path / "new.md", "one\n")
    assert (tmp_path / "new.md").read_bytes() == b"one\n"


def test_a_fix_changes_only_its_words_in_a_crlf_file(repo):
    (repo.root / "docs/a.md").write_bytes(b"\xef\xbb\xbfThe IO queue.\r\n\r\nMore text.\r\n")
    repo.cli("check", "--fix", "--unsafe-fixes", "--select", "V101")
    assert (repo.root / "docs/a.md").read_bytes() == b"\xef\xbb\xbfThe DMA queue.\r\n\r\nMore text.\r\n"


def test_rename_and_deprecate_keep_line_endings(repo):
    (repo.root / "docs/a.md").write_bytes(b"The [tiler](term:tiler).\r\n")
    entry = repo.root / "docs/glossary/dataflow_unit.yaml"
    entry.write_bytes(entry.read_bytes().replace(b"\n", b"\r\n"))
    repo.cli("term", "rename", "tiler", "splitter")
    repo.cli("term", "rename", "compute_queue", "math_queue")
    assert (repo.root / "docs/a.md").read_bytes() == b"The [tiler](term:splitter).\r\n"
    assert b"deprecated: math_queue\r\n" in entry.read_bytes()


def test_front_matter_is_read_after_a_byte_order_mark(repo):
    (repo.root / "docs/a.md").write_bytes(b"\xef\xbb\xbf---\nwutt:\n  requires: [missing.md]\n---\nText.\n")
    assert "O106" in repo.codes()


def test_a_symlinked_page_is_checked_at_its_place_in_the_docs(repo):
    repo.write("README.md", "The IO queue.\n")
    (repo.root / "docs/index.md").symlink_to(Path("../README.md"))   # a Path, because Windows needs its own slashes here
    assert [(d.code, d.file) for d in repo.check(select=["V101"])] == [("V101", "docs/index.md")]
    assert "V101" in repo.cli("check", "docs/index.md").output
    assert repo.cli("scope", "docs/index.md").output.startswith("docs/index.md  requires: nothing")
    assert repo.cli("render", "--out", "out").exit_code == 0 and (repo.root / "out/index.md").is_file()


def test_links_to_files_that_are_not_pages(repo):
    repo.write("wutt.yaml", "version: 1\nexclude: [drafts/**]\n")
    repo.write("README.md", "Hello.\n")
    repo.write("docs/drafts/d.md", "Draft.\n")
    repo.write("docs/sub/a.md", "[Readme](../../README.md), [draft](/drafts/d.md#x), [gone](../gone.md).\n")
    found = repo.check(select=["R104"])
    assert [d.surface for d in found] == ["gone"]


def test_two_entries_for_one_id(repo):
    repo.write("docs/glossary/tiler.yml", "name: other\nsummary: Something else.\n")
    found = repo.check(select=["G101"])
    assert [(d.file, d.term) for d in found] == [("docs/glossary/tiler.yml", "tiler")]
    assert repo.facts().terms["tiler"].name == "tiler"


# -- folders that never hold docs ----------------------------------------------------------


def _root_as_docs(repo, extra="") -> None:
    """A project whose docs folder is its root, with a page in every kind of folder that wutt should skip."""
    repo.write("wutt.yaml", f"version: 1\ndocs: .\nglossary: docs/glossary\n{extra}")
    for rel in ("README.md", "guide/build/a.md", "node_modules/x/README.md", "guide/node_modules/y/b.md",
                ".venv/lib/c.md", "env/lib/d.md", ".git/e.md", ".github/CONTRIBUTING.md", ".vitepress/theme/f.md"):
        repo.write(rel, "The IO queue.\n")
    for venv in (".venv", "env"):
        repo.write(f"{venv}/pyvenv.cfg", "home = /usr/bin\n")
    repo.write(".vitepress/config.js", "export default {}\n")


def test_folders_that_never_hold_docs_are_skipped(repo):
    _root_as_docs(repo)
    assert sorted(repo.facts().pages) == ["README.md", "guide/build/a.md"]
    repo.cli("check", "--fix", "--unsafe-fixes", "--select", "V101")
    assert repo.read("README.md") == "The DMA queue.\n" and repo.read("node_modules/x/README.md") == "The IO queue.\n"


def test_a_hidden_folder_can_be_read_on_request(repo):
    _root_as_docs(repo, 'exclude: [guide/, "!.github/"]\n')
    assert sorted(repo.facts().pages) == [".github/CONTRIBUTING.md", "README.md"]


def test_a_docs_folder_may_itself_be_in_a_skipped_place(repo):
    repo.write("node_modules/.docs/a.md", "The IO queue.\n")
    repo.write("wutt.yaml", "version: 1\ndocs: node_modules/.docs\nglossary: docs/glossary\n")
    assert sorted(repo.facts().pages) == ["a.md"]


def test_render_leaves_dependencies_behind_but_copies_hidden_folders(repo, tmp_path_factory):
    _root_as_docs(repo)
    out = tmp_path_factory.mktemp("site") / "out"   # inside the docs folder, wutt would refuse it
    assert repo.cli("render", "--out", str(out)).exit_code == 0
    copied = {p.relative_to(out).as_posix() for p in out.rglob("*") if p.is_file()}
    assert ".vitepress/config.js" in copied and "guide/build/a.md" in copied   # site generators keep settings there
    assert not [p for p in copied if p.startswith((".git/", ".venv/", "env/")) or "node_modules" in p]


# -- the cache ------------------------------------------------------------------------


class _Payload:
    def __reduce__(self):
        import os
        return os.mkdir, ("code-ran",)


def test_a_planted_cache_never_runs_code(repo, monkeypatch):
    """.wutt/cache can arrive with a cloned repo. An earlier version loaded pickles from it."""
    monkeypatch.chdir(repo.root)
    repo.write("docs/a.md", "The tiler.\n")
    repo.check()
    for name in ("pages/x.pickle", "words.json", "seen.json"):
        path = repo.root / ".wutt/cache" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(pickle.dumps(_Payload()))
    repo.write("docs/a.md", "The tiler, changed.\n")   # that version went through the stale entries when a page changed
    repo.check()
    assert not (repo.root / "code-ran").exists()


def test_remembering_replaces_a_file_in_one_step_and_deletes_only_its_own(repo, monkeypatch):
    folder = repo.root / ".wutt/cache/notes"
    for i in range(5):
        repo.age_cache("notes")
        remember(repo.root, "notes", f"../{i}", i, 3)     # a key comes from outside, and must not lead out of the folder
    repo.write(".wutt/cache/notes/mine.json", "{}")
    remember(repo.root, "notes", "../5", 5, 3)
    assert [recall(repo.root, "notes", f"../{i}", int) for i in range(6)] == [None, None, None, 3, 4, 5]
    assert len(list(folder.iterdir())) == 4 and (folder / "mine.json").is_file()
    assert recall(repo.root, "notes", None, int) is None

    def stopped(*args):
        raise KeyboardInterrupt
    monkeypatch.setattr("os.replace", stopped)
    with pytest.raises(KeyboardInterrupt):
        remember(repo.root, "notes", "../5", "half", 3)
    assert recall(repo.root, "notes", "../5", int) == 5        # whoever reads now gets the old value, not half a file


def test_the_cache_ignores_itself_in_git(repo):
    files.write_cache(repo.root, "x.json", [1])
    assert repo.read(".wutt/.gitignore").splitlines()[-1] == "*"
    assert files.read_cache(repo.root, "x.json", list[int]) == [1]
    assert files.read_cache(repo.root, "y.json", list[int]) is None


@pytest.mark.parametrize("text", ['[1]', '"x"', '5', 'null', '{"a": 5}', '{"docs/a.md": [[1]]}', '{"docs/a.md": 5}', "[" * 50_000, '{"a": NaN}',
                                  '{"made_by": 1}', '{"for": "x", "plurals": {"tiler": 5}, "zipf": {"tiler": "x"}}'])
def test_a_planted_cache_of_any_form_stops_nothing(repo, monkeypatch, text):
    """A list instead of an object ended the hooks and even `wutt check` with a traceback."""
    repo.write("docs/a.md", "The [x](term:nope) and [b](b.md).\n")   # an error and a warning

    def hook(event, tool):
        return repo.cli("hook", "claude", "--event", event, stdin=json.dumps({
            "cwd": str(repo.root), "session_id": "s1", "tool_name": tool, "duration_ms": 50, "tool_use_id": "t1",
            "tool_input": {"file_path": "docs/a.md", "command": "echo"}}))
    events = [("pre-shell", "Bash"), ("post-edit", "Bash"), ("post-edit", "Write"), ("stop", "")]
    for event in events:                                   # so there is one of each file
        hook(*event)
    planted = [p for p in (repo.root / ".wutt/cache").rglob("*.json")]
    assert {"seen.json", "errors.json", "files.json"} <= {p.name for p in planted} and len(planted) > 5
    for path in (*planted, repo.root / ".wutt/cache/words.json", files.home() / "words.json"):
        path.write_text(text, encoding="utf-8")
    for name, value in (("_PLURALS", {}), ("_ZIPF", {})):  # as in a new process
        monkeypatch.setattr(words, name, value)
    assert repo.cli("check").output.count("R101") == 1
    for event in events:
        for path in planted:
            path.write_text(text, encoding="utf-8")
        res = hook(*event)
        assert "Traceback" not in res.output and res.exit_code in (0, 2), res.output
        assert event != ("post-edit", "Write") or ("R101" in res.output and "R104" in res.output)


def test_a_project_cannot_bring_answers_about_words(repo, monkeypatch):
    """With a high frequency for a term in the cache of the project, wutt took it for an ordinary word, and no longer
    reported it."""
    repo.write("docs/a.md", "The tiler is late.\n")
    assert "O101" in repo.codes()
    saved = json.loads((files.home() / "words.json").read_text(encoding="utf-8"))
    assert saved["zipf"]["tiler"] < 3 and "tilers" in saved["plurals"]["tiler"]
    for made_by in ("for", "made_by"):
        repo.write(".wutt/cache/words.json", json.dumps({made_by: saved["made_by"], "plurals": {}, "zipf": {"tiler": 7}}))
        for name in ("_PLURALS", "_ZIPF"):
            monkeypatch.setattr(words, name, {})
        assert "O101" in repo.codes()


# -- a project that isn't there -----------------------------------------------------------


@pytest.mark.parametrize("text,message", [
    ("version: 1\ndocs: documentation\n", "wutt.yaml:2: docs: there is no folder 'documentation'"),
    ("version: 1\nglossary: docs/glosary\n", "wutt.yaml:2: glossary: there is no folder 'docs/glosary'"),
    ("- docs\n", "wutt.yaml:1: expected settings such as `docs: docs`, not a list or a single value"),
])
def test_a_misconfigured_project_does_not_pass(repo, text, message):
    repo.write("wutt.yaml", text)
    with pytest.raises(ConfigError) as e:
        repo.facts()
    assert str(e.value) == message
    assert repo.cli("check").exit_code == 2


def test_an_empty_glossary_is_visible_in_the_summary(tmp_path):
    from conftest import Repo
    r = Repo(tmp_path)   # git doesn't keep empty folders, so a missing default glossary is an empty one
    r.write("wutt.yaml", "version: 1\n")
    r.write("docs/a.md", "Text.\n")
    res = r.cli("check")
    assert res.exit_code == 0 and res.output == "0 errors, 0 warnings (1 page, 0 terms)\n"


def test_paths_limit_the_report_and_the_fixes(repo):
    repo.write("docs/a.md", "The IO queue a.\n")
    repo.write("docs/b.md", "The IO queue b.\n")
    args = ("--select", "V101", "--unsafe-fixes")
    diff = repo.cli("check", "docs/a.md", "--diff", *args).output
    assert "docs/a.md" in diff and "docs/b.md" not in diff
    assert "Fixed 1 problem." in repo.cli("check", "docs/a.md", "--fix", *args).output
    assert (repo.read("docs/a.md"), repo.read("docs/b.md")) == ("The DMA queue a.\n", "The IO queue b.\n")
    assert "V101" not in repo.cli("check", "docs/a.md", "--select", "V101", "--statistics").output
    assert repo.cli("check", ".", "--select", "V101").output.count("V101") == 1
    res = repo.cli("check", "docs/typo.md")
    assert res.exit_code == 2 and "there is no file or folder 'docs/typo.md'" in res.output


# -- render replaces a folder ----------------------------------------------------------------


def test_render_refuses_to_replace_anything_it_did_not_write(repo, monkeypatch):
    repo.write("docs/a.md", f"The [tiler](def:tiler) {LONG}.\n")
    repo.write("notes/keep.txt", "mine")
    (repo.root / "empty").mkdir()
    facts, root = repo.facts(), repo.root
    refused = {root: "contains the project", root.parent: "contains the project", root / "docs": "overlaps",
               root / "docs/build": "overlaps", root / "notes": "isn't empty", root / "wutt.yaml": "is a file"}
    for target, why in refused.items():
        assert why in (render.unsafe_target(facts, target) or ""), target
    for target in (root / "empty", root / "new/out"):
        assert render.unsafe_target(facts, target) is None

    def never(path):
        raise AssertionError(f"wutt tried to delete {path}")
    monkeypatch.setattr(render.shutil, "rmtree", never)
    for target in refused:
        assert repo.cli("render", "--out", str(target)).exit_code == 2
        with pytest.raises(ValueError):
            render.render(facts, target)


# -- init -------------------------------------------------------------------------------------


def test_init_keeps_an_existing_setup(tmp_path):
    from conftest import Repo
    r = Repo(tmp_path)
    r.write("wutt.yaml", "version: 1\ndocs: site-src\n")
    assert r.cli("init").exit_code == 0
    assert (tmp_path / "site-src/glossary").is_dir() and not (tmp_path / "docs").exists()
    assert r.cli("init", "--docs", "other").exit_code == 2
    r.write(".claude/settings.json", '{ // a comment\n "a": 1}')
    res = r.cli("init", "--agent", "claude")
    assert res.exit_code == 2 and "isn't plain JSON" in res.output
    assert r.read(".claude/settings.json").startswith("{ // a comment")
    assert r.cli("init", "--agent", "cursor").exit_code == 2


@pytest.mark.parametrize("agent, file, settings, problem", [
    ("claude", ".claude/settings.json", {"hooks": None}, "`hooks` isn't an object"),
    ("claude", ".claude/settings.json", {"hooks": []}, "`hooks` isn't an object"),
    ("claude", ".claude/settings.json", {"hooks": {"Stop": "x"}}, "`Stop` isn't a list"),
    ("claude", ".claude/settings.json", {"permissions": None}, "`permissions` isn't an object"),
    ("claude", ".claude/settings.json", {"permissions": {"allow": "x"}}, "`allow` isn't a list"),
    ("codex", ".codex/hooks.json", {"hooks": None}, "`hooks` isn't an object"),
    ("antigravity", ".agents/hooks.json", {"wutt": []}, "`wutt` isn't an object"),
    ("antigravity", ".agents/hooks.json", {"wutt": {"PostToolUse": None}}, "`PostToolUse` isn't a list"),
])
def test_init_changes_nothing_if_it_cannot_add_the_hooks(tmp_path, agent, file, settings, problem):
    """It ended with a traceback, after it had already written wutt.yaml."""
    r = Repo(tmp_path)
    before = r.write(file, json.dumps(settings)).read_bytes()
    res = r.cli("init", "--agent", agent)
    assert (res.exit_code, res.output) == (2, f"wutt: {file}: {problem}, so wutt can't add its hooks\n")
    assert (tmp_path / file).read_bytes() == before
    assert [p for p in tmp_path.rglob("*") if p.is_file()] == [tmp_path / file]


def test_init_leaves_hooks_alone_that_it_does_not_understand(tmp_path):
    r = Repo(tmp_path)
    odd = ["x", {"hooks": None}, {"hooks": ["x", {"command": None}]}]
    r.write(".claude/settings.json", json.dumps({"hooks": {"Stop": odd}}))
    assert r.cli("init", "--agent", "claude").exit_code == 0
    stop = json.loads(r.read(".claude/settings.json"))["hooks"]["Stop"]
    assert stop[:-1] == odd and stop[-1]["hooks"][0]["command"].endswith("wutt hook claude --event stop")


def test_init_keeps_the_line_endings_and_byte_order_mark_of_the_settings(tmp_path):
    r = Repo(tmp_path)
    path = r.write(".claude/settings.json", "")
    path.write_bytes(codecs.BOM_UTF8 + b'{\r\n  "model": "opus"\r\n}\r\n')
    assert r.cli("init", "--agent", "claude").exit_code == 0
    raw = path.read_bytes()
    assert raw.startswith(codecs.BOM_UTF8) and raw.count(b"\r\n") == raw.count(b"\n") > 3
    settings = json.loads(raw.decode("utf-8-sig"))
    assert settings["model"] == "opus" and "Stop" in settings["hooks"]


def test_init_can_name_the_command(tmp_path):
    from conftest import Repo
    r = Repo(tmp_path)
    for _ in range(2):   # running it again adds nothing
        assert r.cli("init", "--agent", "claude", "--command", ".venv/bin/wutt").exit_code == 0
    hooks = json.loads(r.read(".claude/settings.json"))["hooks"]
    commands = [h["command"] for event in hooks.values() for e in event for h in e["hooks"]]
    assert commands == ['"$CLAUDE_PROJECT_DIR"/.venv/bin/wutt hook claude --event post-edit',
                        '"$CLAUDE_PROJECT_DIR"/.venv/bin/wutt hook claude --event post-edit',
                        '"$CLAUDE_PROJECT_DIR"/.venv/bin/wutt hook claude --event stop']
    skill = r.read(".claude/skills/wutt/SKILL.md")
    assert "Bash(.venv/bin/wutt scope *)" in skill and "\n!`.venv/bin/wutt skill context" in skill
    assert "{{" not in skill


def test_the_default_command_is_a_path_only_inside_the_project(tmp_path, monkeypatch):
    from wutt import skill
    exe = tmp_path / (".venv/Scripts/wutt.exe" if os.name == "nt" else ".venv/bin/wutt")
    exe.parent.mkdir(parents=True)
    exe.write_text("#!/bin/sh\n")
    exe.chmod(0o755)
    monkeypatch.setattr(skill.sys, "executable", str(exe.resolve().with_name("python")))
    assert Path(skill.default_command(tmp_path)) == exe.relative_to(tmp_path)
    assert skill.default_command(tmp_path / "elsewhere") == "wutt"


@pytest.mark.parametrize("folder, command", [
    ("my tools", '"my tools/wutt.exe"' if os.name == "nt" else "'my tools/wutt'"), ("$(touch hit)", "wutt"),
    ("a` !`touch hit", "wutt"), ("a'b", "wutt")])
def test_the_default_command_is_quoted_or_left_out(tmp_path, monkeypatch, folder, command):
    """It goes into a shell, and into the YAML and the Markdown of the skill."""
    from wutt import skill
    exe = tmp_path / folder / ("wutt.exe" if os.name == "nt" else "wutt")
    exe.parent.mkdir()
    exe.write_text("#!/bin/sh\n")
    exe.chmod(0o755)
    monkeypatch.setattr(skill.sys, "executable", str(exe.resolve().with_name("python")))
    assert skill.default_command(tmp_path).replace(".EXE", ".exe") == command   # Windows writes it as it likes


def test_version_and_unknown_formats(repo):
    from wutt import __version__
    assert repo.cli("--version").output == f"wutt {__version__}\n"
    for args in (["spine", "--format", "svg"], ["rule", "--all", "--format", "html"], ["check", "-f", "xml"]):
        res = repo.cli(*args)
        assert res.exit_code == 2 and "is not one of" in res.output
