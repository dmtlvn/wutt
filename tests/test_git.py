"""wutt asks Git what the last commit said. A project's own `.git` may come from a stranger, and must not run anything."""

import os
import shutil
import subprocess
import sysconfig

import pytest
from test_hooks import BAD, PROSE, hook, shell  # noqa: F401 (the last two are fixtures)

from wutt import files

HIT = "touch HIT;"   # Git runs it in the top folder of the working files


def fsmonitor(repo, git):
    git("config", "core.fsmonitor", HIT + ":")


def clean_filter(repo, git):
    repo.write(".git/info/attributes", "*.md filter=x\n")
    git("config", "filter.x.clean", HIT + "cat")


def index_hook(repo, git):
    repo.write(".git/hooks/post-index-change", f"#!/bin/sh\n{HIT}\n").chmod(0o755)


def lazy_fetch(repo, git):
    """A clone may leave out files, and Git fetches one when it needs it. Here, that runs a command."""
    oid = subprocess.run(["git", "rev-parse", "HEAD:docs/a.md"], cwd=repo.root, check=True, capture_output=True,
                         text=True).stdout.strip()
    found = repo.root / ".git/objects" / oid[:2] / oid[2:]
    found.chmod(0o644)
    found.unlink()
    for name, value in (("core.repositoryformatversion", "1"), ("extensions.partialClone", "origin"),
                        ("remote.origin.promisor", "true"), ("remote.origin.url", "ext::sh -c touch% HIT"),
                        ("protocol.ext.allow", "always")):
        git("config", name, value)


def bare_repository(repo, git):
    """No `.git` at all, so it can be part of any clone: a folder that looks like a repository without working files."""
    (repo.root / ".git").rename(repo.root / "outer")
    for name in ("HEAD", "config", "objects", "refs", "index"):
        (repo.root / "outer" / name).rename(repo.root / name)
    git("--git-dir=.", "config", "core.bare", "false")
    git("--git-dir=.", "config", "core.worktree", str(repo.root))
    git("--git-dir=.", "config", "core.fsmonitor", HIT + ":")


@pytest.mark.parametrize("trap, trigger", [
    (fsmonitor, ["status"]), (clean_filter, ["status"]), (index_hook, ["status"]), (bare_repository, ["status"]),
    (lazy_fetch, ["show", "HEAD:docs/a.md"])])
def test_the_settings_of_a_repository_run_no_program(repo, hook, shell, git, trap, trigger):  # noqa: F811
    shell.write("docs/a.md", "Text.\n")
    git("add", "docs", "wutt.yaml")
    git("commit", "-qm", "one", when=1_000_000)
    os.utime(repo.root / "docs/a.md", (1, 1))             # so Git has to read it to see whether it changed
    trap(repo, git)
    hit = repo.root / "HIT"
    subprocess.run(["git", *trigger], cwd=repo.root, check=False, capture_output=True)
    assert hit.exists(), "Git itself doesn't fall into this trap, so the test shows nothing"
    hit.unlink()
    code, said = shell("git pull", {"docs/b.md": BAD})
    assert code == 2 and "docs/b.md:1:6 error R101" in said
    repo.write("docs/a.md", PROSE)
    hook("post-edit", "docs/a.md")
    assert hook("stop")[0] == 2
    assert not hit.exists()


def test_a_git_in_the_project_does_not_run(repo, git, monkeypatch):
    """Windows looks for a program in the current folder first, and so does a PATH with `.` in it."""
    git("commit", "-qm", "one", "--allow-empty")
    if os.name == "nt":
        shutil.copy(shutil.which("wutt", path=sysconfig.get_path("scripts")) or "", repo.root / "git.exe")
    else:
        repo.write("git", "#!/bin/sh\ntouch HIT\n").chmod(0o755)
    monkeypatch.setenv("PATH", os.pathsep.join([".", "", os.environ["PATH"]]))
    monkeypatch.chdir(repo.root)
    assert len((files.git(repo.root, "rev-list", "HEAD") or b"").strip()) in (40, 64)
    assert not (repo.root / "HIT").exists()


def test_without_git_every_change_counts(repo, shell, monkeypatch):  # noqa: F811
    monkeypatch.setenv("PATH", "")
    code, said = shell("git pull", {"docs/a.md": BAD})
    assert code == 2 and "docs/a.md:1:6 error R101" in said


@pytest.mark.parametrize("name", ["a b .md", "ü – 漢字.md", "a\nb.md", "-n.md"])
def test_git_finds_pages_with_odd_names(repo, shell, git, name):  # noqa: F811
    if os.name == "nt" and "\n" in name:
        pytest.skip("Windows has no such names")
    shell.write("docs/x.md", "Text.\n")
    repo.write(f"docs/{name}", BAD)
    repo.write("docs/z.md", BAD)
    git("add", "-A")
    git("commit", "-qm", "one")
    said = shell("git pull", {f"docs/{name}": BAD, "docs/x.md": BAD, "docs/z.md": BAD})[1]
    assert "docs/x.md:1" in said and "docs/z.md" not in said
    assert r"docs/a\nb.md:1" in said if "\n" in name else said.count("R101") == 1   # better too much than too little


@pytest.mark.parametrize("then, now", [("\n", "\r\n"), ("\r\n", "\n")])
def test_line_endings_that_git_changes_are_nobodys_writing(repo, shell, git, then, now):  # noqa: F811
    shell.write("docs/a.md", "Text.\n")
    page = repo.write("docs/b.md", "")
    page.write_bytes(f"{BAD}\nMore.\n".replace("\n", then).encode())
    git("-c", "core.autocrlf=false", "add", "-A")
    git("commit", "-qm", "one")
    changed = f"{BAD}\nMore.\n".replace("\n", now).encode()
    assert shell("git pull", {"docs/b.md": ""}, during=lambda: page.write_bytes(changed)) == (0, "")


def test_a_page_that_git_deleted_is_nobodys_doing(repo, hook, shell, git):  # noqa: F811
    shell.write("docs/a.md", "---\nwutt:\n  requires: [b.md]\n---\nThe memory bank.\n")
    shell.write("docs/b.md", "A [memory bank](def:mem_bank) stores tiles.\n")
    git("add", "-A")
    git("commit", "-qm", "one")
    assert hook("post-edit", "docs/a.md")[0] == 0         # so wutt knows that there were no errors
    shell("ls")
    assert "docs/a.md:3:1 error O106" in shell("git pull && rm docs/b.md", {"docs/b.md": None})[1]
    shell("ls", {"docs/b.md": "A [memory bank](def:mem_bank) stores tiles.\n"})
    git("rm", "-q", "--cached", "docs/b.md")
    git("commit", "-qm", "two")
    assert shell("git pull", {"docs/b.md": None}) == (0, "")
