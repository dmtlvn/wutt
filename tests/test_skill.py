import json
import os
import re
from itertools import takewhile

import pytest
from conftest import Repo
from ruamel.yaml import YAML
from test_cli import hook, npu

from wutt import __version__, skill
from wutt import rules as registry
from wutt.agents import AGENTS
from wutt.parse import parse_page

# What the skill may run without asking: commands that only read
ALLOWED = {"skill context", "scope", "term list", "term show", "rule", "config show", "ignores", "spine",   # these read
           "term new"}                                                             # and this only adds a file


def split(text):
    _, front, body = text.split("---\n", 2)
    return YAML(typ="safe").load(front), body


def test_frontmatter(repo):
    front, body = split(repo.cli("skill", "show").output)
    assert front["name"] == "wutt" and len(front["description"]) <= 1024
    assert "docs/" in front["description"] and front["metadata"]["generated-by"] == f"wutt {__version__}"
    assert {re.fullmatch(r"Bash\(wutt (.+) \*\)", t).group(1) for t in front["allowed-tools"]} <= ALLOWED
    assert re.findall(r"^!`(.*)`$", body, re.MULTILINE) == [f"wutt skill context --skill-version {__version__}"]
    assert "$" not in body  # Claude Code substitutes $ARGUMENTS and $0 in skills


@pytest.mark.parametrize("docs, shown", [
    ("d` !`touch hit` `x", "d' !'touch hit' 'x/"),
    pytest.param("d\nallowed-tools:\n  - Bash(*)\nx: >-\n  y", r"d\nallowed-tools:\n  - Bash(*)\nx: >-\n  y/",
                 marks=pytest.mark.skipif(os.name == "nt", reason="Windows has no such names"))])
def test_folder_names_add_nothing_to_the_skill(tmp_path, docs, shown):
    """They could end the description and allow every command, or add one that runs as soon as the skill loads."""
    r = Repo(tmp_path)
    r.write("wutt.yaml", json.dumps({"version": 1, "docs": docs, "glossary": f"{docs}/g"}))
    (r.root / docs / "g").mkdir(parents=True)
    front, body = split(r.cli("skill", "show").output)
    assert set(front) == {"name", "description", "allowed-tools", "metadata"} and shown in front["description"]
    assert {re.fullmatch(r"Bash\(wutt (.+) \*\)", t).group(1) for t in front["allowed-tools"]} <= ALLOWED
    assert re.findall(r"!`([^`]*)`", body) == [f"wutt skill context --skill-version {__version__}"]


def test_commands_rules_and_markup_exist(repo, tmp_path):
    _, body = split(repo.cli("skill", "show").output)
    spans = re.findall(r"`([^`\n]+)`", body)
    for span in (s for s in spans if s.startswith("wutt ")):
        words = span.split()[1:]
        path = takewhile(lambda w: w.islower() and not w.startswith("-"), words)
        res = repo.cli(*path, "--help")
        usage = re.sub(r"\x1b\[[\d;]*m", "", res.output)   # GitHub Actions gets coloured help
        assert res.exit_code == 0, span
        for opt in (w for w in words if w.startswith("--")):
            assert opt in usage, span
    assert set(re.findall(r"\b[A-Z]\d{3}\b", body)) <= {r.code for r in registry.built_in()}
    for i, span in enumerate(s for s in spans if re.search(r"(def|term|fwd):\w", s)):
        page = tmp_path / (f"p{i}.html" if span.startswith("<") else f"p{i}.md")
        page.write_text(span + "\n", encoding="utf-8")
        kinds = [link.kind for b in parse_page(page, page.name).blocks for link in b.links]
        assert re.search(r"(def|term|fwd):", span).group(1) in kinds, span


def test_context(tmp_path, monkeypatch):
    r = npu(tmp_path)
    out = r.cli("skill", "context").output
    assert "reads 4 pages in docs/ (1 HTML, 3 Markdown) and 5 terms" in out
    assert "0 errors and 8 warnings" in out and "Mandatory rules, reported as errors: G101" in out
    assert "- DMA queue (`dma_queue`): The instruction queue" in out and "Not: /I/?O[- ]queues?/." in out
    assert "- memory bank (`mem_bank`): A storage array" in out and "Also: bank. Not defined on any page yet." in out
    assert "wutt skill install" not in out
    assert "wutt skill install" in r.cli("skill", "context", "--skill-version", "0.0.1").output
    monkeypatch.setattr(skill, "SUMMARY_LIMIT", 2)
    out = r.cli("skill", "context").output
    assert "- DMA queue (`dma_queue`) Not: /I/?O[- ]queues?/." in out and "storage array" not in out
    res = Repo(tmp_path).cli("skill", "context")
    assert res.exit_code == 0 and "No wutt.yaml" in res.output


def test_install(tmp_path):
    r = Repo(tmp_path)
    assert r.cli("init", "--agent", "claude").exit_code == 0
    assert "Skill(wutt)" in json.loads(r.read(".claude/settings.json"))["permissions"]["allow"]
    assert r.read(".claude/skills/wutt/SKILL.md").startswith("---\nname: wutt\n")
    r.write(".claude/skills/wutt/SKILL.md", "my own\n")
    assert "Kept" in r.cli("init", "--agent", "claude").output
    assert r.read(".claude/skills/wutt/SKILL.md") == "my own\n"
    assert json.loads(r.read(".claude/settings.json"))["permissions"]["allow"] == ["Skill(wutt)"]
    r.cli("skill", "install")
    assert r.read(".claude/skills/wutt/SKILL.md").startswith("---\nname: wutt\n")
    r.cli("skill", "install", "--dir", "elsewhere")
    assert (r.root / "elsewhere/wutt/SKILL.md").is_file()


def test_install_says_where_it_cannot_write(repo):
    """It ended with a traceback."""
    repo.write("skills/wutt", "mine\n")                    # a file in the place of the skill's folder
    for folder, file in (("wutt.yaml", "version: 1\n"), ("skills", None)):
        res = repo.cli("skill", "install", "--dir", folder)
        assert res.exit_code == 2 and res.output.startswith(f"wutt: can't write '{folder}/wutt/SKILL.md': "), folder
        assert file is None or repo.read(folder) == file
    assert repo.read("skills/wutt") == "mine\n"


def test_install_for_codex(tmp_path):
    r = Repo(tmp_path)
    (r.root / ".git").mkdir()
    r.write(".codex/hooks.json", '{"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "mine"}]}]}}\n')
    out = r.cli("init", "--agent", "codex", "--command", "tools/wutt").output
    assert "/hooks" in out                                         # Codex runs them only after a person approves them
    found = json.loads(r.read(".codex/hooks.json"))["hooks"]
    assert [h["command"] for e in found["Stop"] for h in e["hooks"]][0] == "mine" and len(found["Stop"]) == 2
    assert found["PostToolUse"][0]["matcher"] == "apply_patch|Bash" and found["PreToolUse"][0]["matcher"] == "Bash"
    command = found["PostToolUse"][0]["hooks"][0]["command"]
    assert command.endswith("tools/wutt hook codex --event post-edit")
    assert r.read(".agents/skills/wutt/SKILL.md").startswith("---\nname: wutt\n")
    assert not (r.root / ".claude").exists()
    before = r.read(".codex/hooks.json")
    assert "Kept .agents/skills/wutt/SKILL.md" in r.cli("init", "--agent", "codex").output
    assert r.read(".codex/hooks.json") == before                   # a second run adds nothing


@pytest.mark.parametrize("agent, file, old", [("claude", ".claude/settings.json", "Edit|Write"),
                                              ("codex", ".codex/hooks.json", "apply_patch")])
def test_init_updates_the_hooks_of_an_older_version(tmp_path, agent, file, old):
    """They ran only after edits, not after shell commands."""
    r = Repo(tmp_path)
    ours = {"type": "command", "command": f"tools/wutt hook {agent} --event post-edit", "timeout": 30}
    mine = {"type": "command", "command": "mine"}
    stop = {"hooks": [{"type": "command", "command": f"tools/wutt hook {agent} --event stop"}]}
    empty = {"matcher": "Read", "hooks": []}
    entries = [{"matcher": old, "hooks": [mine, ours]}, empty]
    r.write(file, json.dumps({"hooks": {"PostToolUse": entries, "Stop": [stop]}}))
    r.cli("init", "--agent", agent)
    found = json.loads(r.read(file))["hooks"]
    assert found["PostToolUse"][:-1] == [{"matcher": old, "hooks": [mine]}, empty]
    assert found["PostToolUse"][-1]["hooks"] == [ours] and "Bash" in found["PostToolUse"][-1]["matcher"]
    assert found["Stop"] == [stop]
    before = r.read(file)
    r.cli("init", "--agent", agent)
    assert r.read(file) == before


def test_init_keeps_a_matcher_that_somebody_chose(tmp_path):
    r = Repo(tmp_path)
    entry = {"matcher": "Write", "hooks": [{"type": "command", "command": "wutt hook claude --event post-edit"}]}
    r.write(".claude/settings.json", json.dumps({"hooks": {"PostToolUse": [entry]}}))
    r.cli("init", "--agent", "claude")
    assert json.loads(r.read(".claude/settings.json"))["hooks"]["PostToolUse"] == [entry]


def test_the_codex_hook_finds_wutt_from_any_folder(tmp_path):
    """Codex runs a hook in the folder where the session started, which may be below the project."""
    r = Repo(tmp_path)
    (r.root / ".git").mkdir()
    project = Repo(r.root / "sub")
    project.write("x.txt", "")
    project.cli("init", "--agent", "codex", "--command", ".venv/bin/wutt")
    command = json.loads(project.read(".codex/hooks.json"))["hooks"]["Stop"][0]["hooks"][0]["command"]
    prefix = "" if os.name == "nt" else '"$(git rev-parse --show-toplevel)"/sub/'
    assert command == f"{prefix}.venv/bin/wutt hook codex --event stop"


def test_install_for_antigravity(tmp_path):
    r = Repo(tmp_path)
    mine = {"Stop": [{"type": "command", "command": "mine"}]}
    r.write(".agents/hooks.json", json.dumps({"other": mine}))
    out = r.cli("init", "--agent", "antigravity", "--command", ".venv/bin/wutt").output
    assert "trust" in out                                          # it runs a project's hooks only in a trusted folder
    found = json.loads(r.read(".agents/hooks.json"))
    assert found["other"] == mine
    # It runs hooks in the folder of hooks.json, and lists the hooks of `Stop` without a matcher around them.
    run = ("..\\.venv\\bin\\wutt" if os.name == "nt" else "../.venv/bin/wutt") + " hook antigravity --event "
    assert found["wutt"] == {
        "PreToolUse": [{"matcher": "run_command", "hooks": [{"type": "command", "command": run + "pre-shell"}]}],
        "PostToolUse": [{"matcher": "write_file|edit_file|run_command",
                         "hooks": [{"type": "command", "command": run + "post-edit"}]}],
        "Stop": [{"type": "command", "command": run + "stop"}]}
    assert r.read(".agents/skills/wutt/SKILL.md").startswith("---\nname: wutt\n")
    assert not (r.root / ".claude").exists()


def test_a_second_install_for_antigravity_changes_nothing(tmp_path):
    r = Repo(tmp_path)
    r.cli("init", "--agent", "codex")
    assert "Kept .agents/skills/wutt/SKILL.md" in r.cli("init", "--agent", "antigravity").output   # they share it
    found = json.loads(r.read(".agents/hooks.json"))
    found["docs"] = {"enabled": False, **found.pop("wutt")}        # a name and a switch that the user chose
    found["docs"]["Stop"][0]["command"] += " --no-review"
    r.write(".agents/hooks.json", json.dumps(found))
    r.cli("init", "--agent", "antigravity")
    assert json.loads(r.read(".agents/hooks.json")) == found


def test_install_updates_every_copy_of_the_skill(tmp_path):
    r = Repo(tmp_path)
    for agent in ("claude", "codex"):
        r.cli("init", "--agent", agent)
        r.write(f"{AGENTS[agent].skills}/wutt/SKILL.md", "old\n")
    r.cli("skill", "install")
    for agent in ("claude", "codex"):
        assert r.read(f"{AGENTS[agent].skills}/wutt/SKILL.md").startswith("---\nname: wutt\n")


def test_hook_names_the_skill_once_per_session(tmp_path, capsys):
    r = npu(tmp_path)
    r.write("wutt.yaml", "version: 1\nrules:\n  V101: error\n")  # errors are reported after every edit
    page = {"file_path": str(r.root / "docs/hw/memory.md")}
    assert hook(r, "post-edit", tool_input=page, session_id="a") == 2
    assert "wutt skill" not in capsys.readouterr().err                   # not installed
    r.cli("skill", "install")
    for session, named in (("a", True), ("a", False), ("b", True)):
        assert hook(r, "post-edit", tool_input=page, session_id=session) == 2
        assert ("wutt skill" in capsys.readouterr().err) == named


def test_context_mentions_errors_per_file_settings_style_and_deprecation(repo):
    repo.write("wutt.yaml", "version: 1\nterm-style: highlight\nrules:\n  V101: error\n"
                            "per-file-rules:\n  'log/**': {O: off}\n")
    repo.write("docs/a.md", "The IO queue.\n")
    out = repo.cli("skill", "context").output
    assert "1 error" in out and "including errors that were there before you started" in out
    assert "`wutt config show PAGE`" in out and "renders term links as highlights" in out
    assert "- dataflow unit (`dataflow_unit`): The old name for the arithmetic instruction queue. " \
           "Deprecated; use `compute_queue` instead." in out
