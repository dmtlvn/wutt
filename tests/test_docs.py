"""wutt's own docs: they pass wutt, and what is generated from the code matches the code."""

import re
from pathlib import Path

import pytest
from conftest import Repo

from wutt.rules import Rule

ROOT = Path(__file__).parent.parent
pytestmark = pytest.mark.skipif(not (ROOT / "docs").is_dir(), reason="the docs aren't here (e.g. under mutmut)")


def test_docs_pass_wutt():
    res = Repo(ROOT).cli("check")
    assert res.exit_code == 0 and res.output.startswith("0 errors, 0 warnings ("), res.output


def test_rules_reference_is_generated_from_the_rules():
    expected = Repo(ROOT).cli("rule", "--all", "--format", "md").output
    assert (ROOT / "docs/reference/rules.md").read_text(encoding="utf-8") == expected


def test_the_interface_for_rules_is_as_documented(repo):
    """A project's own rules rely on these names, so one that goes away has to go from the page, too."""
    text = (ROOT / "docs/writing-rules.md").read_text(encoding="utf-8")
    repo.write("docs/a.md", "The [tiler](fwd:tiler) runs.\n")
    facts = repo.facts()
    page = facts.pages["a.md"]
    facts_names = re.findall(r"`facts\.(\w+)", text)
    assert len(facts_names) > 8 and [n for n in facts_names if not hasattr(facts, n)] == []
    helpers = re.findall(r"`self\.(at\w*)\(", text)
    assert set(helpers) == {n for n in vars(Rule) if n.startswith("at")}

    def names(line_with):
        line = next(ln for ln in text.splitlines() if line_with in ln)
        return re.findall(r"`(\w+)`", line.split(line_with, 1)[1])
    for thing, line_with in ((page, "every page by its path"), (facts.terms["tiler"], "every term by its ID"),
                             (page.mentions[0], "A mention has a")):
        found = names(line_with)
        assert len(found) > 5
        assert [n for n in found if not (hasattr(thing, n) or hasattr(page.page, n))] == [], line_with


def test_the_installed_skill_is_current():
    installed = ROOT / ".claude/skills/wutt/SKILL.md"
    if not installed.is_file():
        pytest.skip("not in the source archive")
    expected = Repo(ROOT).cli("skill", "show", "--command", ".venv/bin/wutt").output
    assert installed.read_text(encoding="utf-8") == expected, "run `.venv/bin/wutt skill install`"


RECORDS = sorted((ROOT / "docs/adr").glob("0*.md"))


@pytest.mark.parametrize("path", RECORDS, ids=[p.stem for p in RECORDS])
def test_a_decision_record_has_the_form_of_the_template(path):
    """The template is in `.claude/skills/adr/SKILL.md` (ADR 0030)."""
    text = path.read_text(encoding="utf-8")
    title = re.match(r"# (\d{4})\. (.+)\n\n\*\*Status:\*\* (.+), \d{4}-\d\d-\d\d\n", text)
    assert title, "a record starts with its number and title, and then its status with a date"
    number, decision, status = title.groups()
    assert path.name.startswith(f"{number}-")
    assert re.fullmatch(r"proposed|accepted|deprecated|superseded by \[(\d{4})\]\(\1-[\w-]+\.md\)", status)

    _, *parts = re.split(r"^## (.+)\n", text, flags=re.MULTILINE)
    sections = dict(zip(parts[::2], parts[1::2], strict=True))
    required = ["Context", "Decision", "Alternatives", "Consequences"]
    assert list(sections) in (required, [*required, "Notes"], [*required, "Related"], [*required, "Notes", "Related"])
    assert "\n- **" in sections["Alternatives"], "a record names at least one option that was rejected"
    labels = re.findall(r"^- \*\*(.+?):\*\* \S", sections["Consequences"], re.MULTILINE)
    assert labels == ["Good", "Bad", "Risks and follow-ups", "Revisit if"]

    index = (ROOT / "docs/adr/README.md").read_text(encoding="utf-8")
    assert f"| [{number}]({path.name}) | {decision} | {status} |" in index.splitlines()


def test_the_index_lists_every_decision_record():
    index = (ROOT / "docs/adr/README.md").read_text(encoding="utf-8")
    assert re.findall(r"^\| \[\d{4}\]\((.+?)\)", index, re.MULTILINE) == [p.name for p in RECORDS]
