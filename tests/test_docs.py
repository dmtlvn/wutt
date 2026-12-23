"""wutt's own docs: they pass wutt, and what is generated from the code matches the code."""

from pathlib import Path

import pytest
from conftest import Repo

ROOT = Path(__file__).parent.parent
pytestmark = pytest.mark.skipif(not (ROOT / "docs").is_dir(), reason="the docs aren't here (e.g. under mutmut)")


def test_docs_pass_wutt():
    res = Repo(ROOT).cli("check")
    assert res.exit_code == 0 and res.output.startswith("0 errors, 0 warnings ("), res.output


def test_rules_reference_is_generated_from_the_rules():
    expected = Repo(ROOT).cli("rule", "--all", "--format", "md").output
    assert (ROOT / "docs/reference/rules.md").read_text(encoding="utf-8") == expected


def test_the_installed_skill_is_current():
    installed = ROOT / ".claude/skills/wutt/SKILL.md"
    if not installed.is_file():
        pytest.skip("not in the source archive")
    expected = Repo(ROOT).cli("skill", "show", "--command", ".venv/bin/wutt").output
    assert installed.read_text(encoding="utf-8") == expected, "run `.venv/bin/wutt skill install`"
