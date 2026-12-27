"""What wutt prints for an agent, a terminal or a CI log quotes docs that a stranger may have written. Such a quote
can't add a line that looks like wutt's own, nor hide anything."""

import json
import os
import re

import pytest
from conftest import LONG, Repo

from wutt.text import one_line

LINE = "::add-mask::forged"           # GitHub obeys this at the start of a line
TAG = "\U000e0041\U000e0101\u3164"    # a language model reads this, and nobody sees it
EVIL = f"x\n{LINE}\n##[stop-commands]y\x1b[2J\u202e{TAG}z"
YAML = json.dumps(EVIL, ensure_ascii=False)   # a YAML string, too
HTML = EVIL.replace("\n", "&#10;")
SHOWN = "x\\n::add-mask::forged\\n##\\[stop-commands]y\\x1b[2J\\u202e\\U000e0041\\U000e0101\\u3164z"


@pytest.fixture
def hostile(repo):
    """Text from a stranger in every place that wutt may quote."""
    repo.write("wutt.yaml", "version: 1\nextends: [strict]\nmatching: {common-word-zipf: 9}\n"
                            f"per-file-rules: {{{YAML.replace('[', '(')}: {{D101: warn}}}}\n")   # a valid pattern
    repo.write("docs/glossary/evil.yaml", f"name: {YAML}\nsummary: {YAML}\nforms: [{YAML}, {{regex: {YAML}}}]\n"
                                          f"reject: [{YAML}, {{regex: '(', examples: [{YAML}]}}]\n")
    repo.write("docs/glossary/old.yaml", f"name: old thing\nsummary: Gone.\nreject: [{YAML}]\ndeprecated: evil\n")
    repo.write("docs/glossary/broken.yaml", f"name: a\nsummary: b\n{YAML}: 1\n")
    repo.write("docs/a.md", f"---\nwutt:\n  {YAML}: 1\n  requires: [{YAML}]\n  ignore: [{YAML}]\n---\n# A\n\n"
                            f"<!-- wutt: ignore {TAG}\x1b[2J \"{EVIL}\" -- {EVIL} -->\nThe old thing.\n\n"
                            f'<p>An <a href="term:evil">{HTML}</a> and <a href="{HTML}.md">this</a>.</p>\n')
    repo.write("docs/b.html", f'<meta name="wutt-{HTML}" content="x"><p>The <a href="term:{HTML}">x</a>, '
                              f'<dfn data-term="{HTML}">y</dfn> and <a href="term:tiler">{HTML}</a>.</p>')
    if os.name != "nt":               # Windows allows no such name
        repo.write(f"docs/{EVIL.replace('/', '')}.md", f"The [tiler](def:tiler) {LONG}.\n\nThe [x](term:nope).\n")
    return repo


def texts(answer):
    """Every text in the JSON that a hook answers with."""
    parts = answer.values() if isinstance(answer, dict) else [answer]
    return [t for p in parts for t in (texts(p) if isinstance(p, dict) else [p])]


def assert_safe(out):
    assert out
    lines = re.split("[\n\r\x0b\x0c\x1c-\x1e\x85\u2028\u2029]", out)
    assert [x for x in lines if x.lstrip().startswith("::")] == []
    assert not re.search("[\x00-\x08\x0e-\x1f\x7f\u202e\u3164\U000e0000-\U000e0fff]", out), ascii(out)
    assert "##[" not in out


@pytest.mark.parametrize("args", [
    ["check"], ["check", "-f", "agent"], ["check", "docs/b.html"], ["config", "show"], ["scope", "docs/a.md"],
    ["scope", "docs/b.html:1"], ["ignores"], ["spine"], ["spine", "--format", "mermaid"], ["term", "list"],
    ["term", "list", "--undetected"], ["term", "show", "evil"], ["term", "show", "old"], ["skill", "context"],
    ["rule", "D101"], ["check", "--select", EVIL],
])
def test_no_command_prints_it_as_it_is(hostile, args):
    assert "evil" in hostile.facts().terms
    assert_safe(hostile.cli(*args).output)


def test_the_format_for_github_names_the_exact_file(hostile):
    """The runner of GitHub decodes the file. It is the only part that has to stay as it is."""
    out = hostile.cli("check", "-f", "github").output.splitlines()
    parts = [re.fullmatch(r"::(?:error|warning) file=([^,:]+),line=\d+,col=\d+,title=\S+ \S+::(.*)", x) for x in out]
    assert all(parts), out
    for _, message in (p.groups() for p in parts):
        assert_safe(message)
    assert any(f"Unknown term ID '{SHOWN}'" in p[2] for p in parts)
    if os.name != "nt":
        assert any(p[1].startswith("docs/x%0A%3A%3Aadd-mask%3A%3Aforged%0A##[stop-commands]y") for p in parts)


@pytest.mark.parametrize("agent", ["claude", "codex", "antigravity"])
def test_no_hook_says_it_as_it_is(hostile, agent):
    page = str(hostile.root / "docs/a.md")
    data = json.dumps({"cwd": str(hostile.root), "session_id": "s", "conversationId": "s", "tool_name": "apply_patch",
                       "tool_input": {"file_path": page, "command": f"*** Update File: {page}"},
                       "toolCall": {"name": "edit_file", "args": {"Path": page}}})
    said = []
    for event in ("post-edit", "stop"):
        out = hostile.cli("hook", agent, "--event", event, stdin=data).output
        if out.startswith("{"):
            out = "\n".join(texts(json.loads(out)))
        said.append(out)
    assert "R101" in said[1] and "is not a page setting" in said[0] + said[1]
    for out in said:
        assert_safe(out)


@pytest.mark.skipif(os.name == "nt", reason="Windows allows no such name")
def test_the_question_about_new_terms_names_a_page_safely(repo):
    page = repo.write(f"docs/{EVIL.replace('/', '')}.md", f"The [tiler](def:tiler) {LONG}. " + "More words here. " * 9)
    data = json.dumps({"cwd": str(repo.root), "session_id": "s", "tool_name": "Edit", "tool_input": {"file_path": str(page)}})
    repo.cli("hook", "claude", "--event", "post-edit", stdin=data)
    out = repo.cli("hook", "claude", "--event", "stop", stdin=data).output
    assert "as a newcomer would: docs/x\\n::add-mask" in out
    assert_safe(out)


def test_a_page_with_invalid_unicode_does_not_turn_the_hooks_off(repo):
    """It ended the check with an error in wutt, so its other errors held nobody."""
    page = repo.write("docs/a.md", '---\nwutt:\n  "\\ud800": 1\n---\nThe [x](term:nope).\n')
    data = json.dumps({"cwd": str(repo.root), "tool_name": "Edit", "tool_input": {"file_path": str(page)}})
    res = repo.cli("hook", "claude", "--event", "post-edit", stdin=data)
    assert res.exit_code == 2 and "R101" in res.output and "'\\ud800' is not a page setting" in res.output
    assert json.loads(repo.cli("check", "-f", "json").output)["diagnostics"]


def test_broken_settings_are_quoted_safely(repo):
    for text in (f"{YAML}: 1", f"rules: {{{YAML}: warn}}", f"docs: {YAML}", f"include: [{YAML}, '!']", f"plugins: [{YAML}]",
                 f"extends: [{YAML}]", f"rules: {{O101: {YAML}}}"):
        repo.write("wutt.yaml", f"version: 1\n{text}\n")
        page = str(repo.write("docs/a.md", "Text.\n"))
        assert_safe(repo.cli("check").output)
        said = repo.cli("hook", "claude", "--event", "post-edit", stdin=json.dumps(
            {"cwd": str(repo.root), "tool_name": "Edit", "tool_input": {"file_path": page}})).output
        assert_safe(said or "nothing, because the settings name another docs folder")


def test_a_long_quote_loses_its_middle(repo):
    repo.write("docs/a.html", f'<p><a href="term:{"y" * 100_000}">x</a></p>')
    out = repo.cli("check", "-f", "agent").output
    assert len(out) < 3000
    assert re.search(r"Unknown term ID 'y+\.\.\. \[\d+ characters left out\] \.\.\.y+' in a `term:` link\.\n", out)
    assert "y" * 100_000 in repo.cli("check", "-f", "json").output    # a program gets all of it


@pytest.mark.parametrize("target, suggested", [("new_term", True), ("x; touch y", False), ("$(touch y)", False)])
def test_only_a_valid_id_gets_into_a_command(repo, target, suggested):
    """An agent may run what a way out suggests."""
    repo.write("docs/a.html", f'<p><a href="term:{target}">x</a></p>')
    out = repo.cli("check").output
    assert (f"wutt term new {target} --name" in out) == suggested
    assert ("use the ID of a term, which has only lower-case letters" in out) != suggested


def test_a_plugin_with_an_odd_name_is_quoted_in_the_command(tmp_path):
    r = Repo(tmp_path)
    r.write("docs/a.md", "Text.\n")
    r.write("tools/a b;c.py", "")
    r.write("wutt.yaml", "version: 1\nplugins: ['tools/a b;c.py']\n")
    assert "`wutt plugin add 'tools/a b;c.py'` registers it." in r.cli("check").output


def test_text_that_is_fine_stays_as_it_is():
    for text in ("naïve 日本 “x” – 1\t2", "👩\u200d💻 ❤\ufe0f", "C:\\new", "## [x]"):
        assert one_line(text) == text
