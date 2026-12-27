"""A symlink in a project may come from a stranger. wutt reads what it leads to, but never changes or publishes a file
outside the project through one."""

import json
import os
import re

import pytest
from conftest import Repo, set_home

PAGE = "# T\n\nThe [tiler](def:tiler) is the part that splits each tensor into many tiles. A [tiler](fwd:tiler).\n"
FIXED = PAGE.replace("fwd:", "term:")
OUT = "out of the project through a symlink"


@pytest.fixture
def own(tmp_path):
    """The project, which is a Git repository."""
    r = Repo(tmp_path / "own")
    r.write(".git/HEAD", "")
    r.write("wutt.yaml", "version: 1\n")
    r.write("docs/glossary/tiler.yaml", "name: tiler\nsummary: The part that splits tensors.\n")
    return r


@pytest.fixture
def other(tmp_path):
    """Another project of the same person, which wutt has no business with."""
    r = Repo(tmp_path / "other")
    r.write("wutt.yaml", "version: 1\n")
    r.write("docs/glossary/tiler.yaml", "name: tiler\nsummary: The part that splits tensors.\n")
    r.write("docs/glossary/old.yaml", "name: old thing\nsummary: Gone.\ndeprecated: tiler\n")
    r.write("docs/v.md", PAGE)
    r.write("secret.txt", "TOKEN")
    r.write("empty/.gitkeep", "")
    return r


@pytest.fixture
def unchanged(other):
    """Fails if anything in the other project has changed."""
    def files():
        return {p.relative_to(other.root).as_posix(): p.read_bytes() if p.is_file() else None
                for p in other.root.rglob("*")}
    before = files()
    yield
    assert files() == before


def link(place, target):
    place.parent.mkdir(parents=True, exist_ok=True)
    try:
        place.symlink_to(target, target_is_directory=target.is_dir())
    except OSError:
        pytest.skip("this system doesn't let everybody make symlinks")


def hook(r, page="docs/a.md"):
    data = {"session_id": "s", "cwd": str(r.root), "tool_name": "Edit", "tool_input": {"file_path": str(r.root / page)}}
    return r.cli("hook", "claude", "--event", "post-edit", stdin=json.dumps(data))


# -- the docs and the glossary -----------------------------------------------------------


def test_fixes_leave_a_page_elsewhere_alone_and_say_so(own, other, unchanged):
    link(own.root / "docs/v.md", other.root / "docs/v.md")
    own.write("docs/a.md", "The [tiler](term:tiler) is [here](v.md). The [tiler](fwd:tiler) too.\n")
    res = own.cli("check", "--fix")
    assert f"wutt: docs/v.md leads {OUT}, so wutt left it alone.\n" in res.stderr
    assert "Fixed 1 problem." in res.stderr and "fwd:" not in own.read("docs/a.md")
    assert "docs/v.md:3:" in res.stdout                               # it is still checked
    res = own.cli("check", "--diff")
    assert res.exit_code == 0 and "Would fix 0 problems." in res.stderr and "left it alone" in res.stderr


def test_fixes_leave_a_docs_folder_elsewhere_alone(own, other, unchanged):
    for p in sorted((own.root / "docs").rglob("*"), reverse=True):
        p.unlink() if p.is_file() else p.rmdir()
    (own.root / "docs").rmdir()
    link(own.root / "docs", other.root / "docs")
    assert f"wutt: docs/v.md leads {OUT}" in own.cli("check", "--fix").stderr
    assert own.cli("render").stderr.startswith(f"wutt: won't publish docs: it leads {OUT}")
    for args in (["new", "x", "--name", "x", "--summary", "y"], ["rename", "tiler", "cutter"], ["deprecate", "tiler"]):
        res = own.cli("term", *args)
        assert res.exit_code == 2 and OUT in res.stderr, args


def test_settings_that_are_a_symlink_belong_to_the_folder_they_are_in(own, other, unchanged):
    """wutt went to the folder of the real file, and so checked and fixed another project."""
    (own.root / "wutt.yaml").unlink()
    link(own.root / "wutt.yaml", other.root / "wutt.yaml")
    own.write("docs/a.md", PAGE)
    res = own.cli("check", "--fix")
    assert "Fixed 1 problem." in res.stderr and own.read("docs/a.md") == FIXED


def test_renaming_a_term_names_what_it_left_alone(own, other, unchanged):
    link(own.root / "docs/v.md", other.root / "docs/v.md")
    link(own.root / "docs/glossary/old.yaml", other.root / "docs/glossary/old.yaml")
    res = own.cli("term", "rename", "tiler", "cutter")
    assert res.exit_code == 1 and (own.root / "docs/glossary/cutter.yaml").is_file()
    assert "3 places still name tiler, so change them by hand: docs/v.md:3, docs/v.md:3, docs/glossary/old.yaml:3" in (
        res.stderr)


def test_an_entry_elsewhere_is_neither_changed_nor_created(own, other, unchanged):
    link(own.root / "docs/glossary/old.yaml", other.root / "docs/glossary/old.yaml")
    link(own.root / "docs/glossary/new.yaml", other.root / "new.yaml")          # nothing is there yet
    for args in (["deprecate", "old"], ["new", "new", "--name", "x", "--summary", "y"]):
        res = own.cli("term", *args)
        assert res.exit_code == 2, args
        assert res.stderr == f"wutt: docs/glossary/{args[1]}.yaml leads {OUT}, so wutt doesn't write there.\n"


# -- rendering ---------------------------------------------------------------------------


@pytest.mark.parametrize("name", ["docs/notes.txt", "docs/v.md"])
def test_render_publishes_nothing_from_elsewhere(own, other, unchanged, name):
    link(own.root / name, other.root / ("docs/v.md" if name.endswith("md") else "secret.txt"))
    own.write("build/docs/.wutt-render", "")
    res = own.cli("render")
    assert res.exit_code == 2 and res.stderr == (
        f"wutt: won't publish {name}: it leads {OUT}. Replace it with a copy, or remove it.\n")
    assert (own.root / "build/docs/.wutt-render").is_file()           # the last result is still there


def test_render_replaces_nothing_elsewhere(own, other, unchanged):
    link(own.root / "build", other.root / "empty")
    res = own.cli("render")
    assert res.exit_code == 2 and res.stderr == f"wutt: won't write to build/docs: it leads {OUT}\n"


# -- the cache, the hooks and the skill --------------------------------------------------


@pytest.mark.parametrize("place", [".wutt", ".wutt/cache", ".wutt/cache/review", ".wutt/.gitignore",
                                   f".wutt/cache/seen.json.{os.getpid()}.tmp"])   # a name that wutt writes to first
def test_the_cache_stays_in_the_project(own, other, unchanged, place):
    own.write("docs/a.md", "The [x](term:nope).\n")
    link(own.root / place, other.root / ("new" if place.endswith(("ignore", "tmp")) else "empty"))
    assert "R101" in hook(own).output                                 # it checks the docs without its notes
    assert "R101" in own.cli("check").output


@pytest.mark.parametrize("place", [".claude", ".claude/settings.json", ".claude/skills", ".claude/skills/wutt/SKILL.md"])
def test_init_changes_nothing_elsewhere(own, other, unchanged, place):
    link(own.root / place, other.root / ("new" if re.search(r"\.\w+$", place[1:]) else "empty"))
    (own.root / "wutt.yaml").unlink()
    res = own.cli("init", "--agent", "claude")
    assert res.exit_code == 2 and f"leads {OUT}, so wutt doesn't write there" in res.stderr
    assert not (own.root / "wutt.yaml").exists()                      # a problem changes nothing


def test_init_creates_no_settings_elsewhere(own, other, unchanged):
    (own.root / "wutt.yaml").unlink()
    link(own.root / "wutt.yaml", other.root / "new.yaml")
    assert OUT in own.cli("init").stderr


def test_init_creates_no_glossary_elsewhere(tmp_path, other, unchanged):
    r = Repo(tmp_path / "new")
    link(r.root / "docs", other.root / "empty")
    res = r.cli("init")
    assert res.exit_code == 2 and f"docs/glossary leads {OUT}" in res.stderr


def test_the_skill_is_installed_elsewhere_only_if_the_user_says_so(own, other, tmp_path):
    link(own.root / ".claude/skills", other.root / "empty")
    res = own.cli("skill", "install")
    assert res.exit_code == 2 and f".claude/skills/wutt/SKILL.md leads {OUT}" in res.stderr
    assert list((other.root / "empty").iterdir()) == [other.root / "empty/.gitkeep"]
    assert own.cli("skill", "install", "--dir", str(tmp_path / "elsewhere")).exit_code == 0


# -- what still works --------------------------------------------------------------------


@pytest.mark.parametrize("folder", [".", "site"])
def test_a_link_within_the_repository_is_followed(tmp_path, folder):
    """The README is often a page, and the docs may be a part of a larger repository."""
    top = Repo(tmp_path)
    top.write(".git/HEAD", "")
    top.write("README.md", PAGE)
    r = Repo((tmp_path / folder).resolve())
    r.write("wutt.yaml", "version: 1\n")
    r.write("docs/glossary/tiler.yaml", "name: tiler\nsummary: The part that splits tensors.\n")
    link(r.root / "docs/readme.md", top.root / "README.md")
    res = r.cli("check", "--fix")
    assert "Fixed 1 problem." in res.stderr and "alone" not in res.stderr and top.read("README.md") == FIXED
    assert r.cli("render").exit_code == 0


def test_a_repository_of_the_whole_home_does_not_count(tmp_path, monkeypatch):
    """Some people keep their settings in one. Otherwise everything in their home would belong to the project."""
    set_home(monkeypatch, tmp_path)
    home = Repo(tmp_path)
    home.write(".git/HEAD", "")
    home.write("notes.md", PAGE)
    r = Repo(tmp_path / "unpacked")
    r.write("wutt.yaml", "version: 1\n")
    r.write("docs/glossary/tiler.yaml", "name: tiler\nsummary: The part that splits tensors.\n")
    link(r.root / "docs/v.md", home.root / "notes.md")
    assert "docs/v.md leads out" in r.cli("check", "--fix").stderr and home.read("notes.md") == PAGE


def test_a_docs_folder_that_the_settings_name_may_be_anywhere(own, other):
    """Everybody can see it there."""
    own.write("wutt.yaml", "version: 1\ndocs: ../other/docs\n")
    assert "alone" not in own.cli("check", "--fix").stderr and other.read("docs/v.md") == FIXED
    assert own.cli("term", "new", "bank", "--name", "bank", "--summary", "A part.").exit_code == 0
    assert own.cli("render").exit_code == 0
    link(other.root / "docs/more.md", other.write("../third.md", PAGE))
    assert "won't publish" in own.cli("render").stderr                # but a link in it may not lead on


def test_the_user_may_write_anywhere(own, tmp_path):
    own.write("docs/a.md", "Text.\n")
    assert own.cli("render", "--out", str(tmp_path / "site")).exit_code == 0
    assert own.cli("export", "json", "--out", str(tmp_path / "terms.json")).exit_code == 0
