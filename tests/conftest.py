import os
import subprocess
import textwrap
from pathlib import Path

import pytest
from hypothesis import settings
from typer.testing import CliRunner

from wutt.config import Settings
from wutt.engine import run
from wutt.examples import EXAMPLE_GLOSSARY
from wutt.project import load

LONG = "which is explained here in enough words to satisfy the thin definition rule easily"


class Repo:
    """A scratch wutt project."""

    def __init__(self, root: Path):
        self.root = root

    def write(self, rel: str, text: str) -> Path:
        path = self.root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(textwrap.dedent(text).lstrip("\n"), encoding="utf-8")
        return path

    def plugin(self, text: str, rel: str = "tools/plugin.py") -> Path:
        """Write a plugin, name it in the settings, and register it."""
        self.write("wutt.yaml", f"version: 1\nplugins: [{rel}]\n")
        path = self.write(rel, text)
        self.register(rel)
        return path

    def register(self, rel: str) -> None:
        res = self.cli("plugin", "add", rel, "--yes")
        assert res.exit_code == 0, res.output

    def read(self, rel: str) -> str:
        return (self.root / rel).read_text(encoding="utf-8")

    def age_cache(self, name: str) -> None:
        """Make what the cache holds under a name ten seconds older. On Windows, files written at once can have the
        same time, and then nothing says which one is the oldest."""
        for path in (self.root / ".wutt/cache" / name).glob("*"):
            os.utime(path, (0, path.stat().st_mtime - 10))

    def facts(self):
        return load(self.root / "wutt.yaml")

    def check(self, **kw):
        facts = self.facts()
        return run(facts, Settings.from_facts(facts, **kw)).diagnostics

    def codes(self, **kw) -> list[str]:
        return sorted(d.code for d in self.check(**kw))

    def cli(self, *args, stdin=None):
        from wutt.cli import app
        cwd = os.getcwd()
        os.chdir(self.root)
        try:
            return CliRunner().invoke(app, list(args), input=stdin)
        finally:
            os.chdir(cwd)


def set_home(monkeypatch, folder: Path) -> None:
    """Keep the plugins that wutt registers in this folder, on every system."""
    for name in ("HOME", "USERPROFILE", "XDG_CONFIG_HOME", "APPDATA"):
        monkeypatch.setenv(name, str(folder))


@pytest.fixture(scope="session", autouse=True)
def _own_home(tmp_path_factory):
    """No test may see or change what is registered on this computer."""
    with pytest.MonkeyPatch.context() as m:
        set_home(m, tmp_path_factory.mktemp("home"))
        yield


@pytest.fixture
def repo(tmp_path) -> Repo:
    r = Repo(tmp_path)
    r.write("wutt.yaml", "version: 1\n")
    for term_id, text in EXAMPLE_GLOSSARY.items():
        r.write(f"docs/glossary/{term_id}.yaml", text)
    return r


@pytest.fixture
def git(repo):
    """Git in the scratch project, on a branch `main` without commits, and without the settings of whoever runs this."""
    env = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}

    def run_git(*args, when=None):
        who = ("-c", "user.name=a", "-c", "user.email=a@example.com")
        date = {"GIT_COMMITTER_DATE": f"@{int(when)} +0000"} if when else {}
        subprocess.run(["git", *who, *args], cwd=repo.root, env=env | date, check=True, capture_output=True)
    run_git("init", "-q", "-b", "main")
    return run_git


settings.register_profile("default", max_examples=25, deadline=None)
settings.register_profile("thorough", max_examples=500, deadline=None)
settings.register_profile("mutation", max_examples=10, deadline=None, derandomize=True, database=None)
PROFILE = "mutation" if "MUTANT_UNDER_TEST" in os.environ else "default"
settings.load_profile(os.environ.get("HYPOTHESIS_PROFILE", PROFILE))
