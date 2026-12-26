"""Runs the scenario library in tests/scenarios/; its README describes the format."""

import re
from pathlib import Path

import pytest
from ruamel.yaml import YAML

from wutt.config import Settings
from wutt.engine import apply_fixes, run
from wutt.examples import write_project
from wutt.project import load

ROOT = Path(__file__).parent / "scenarios"
SECTION = re.compile(r"^--- (?:(fixed) )?(\S+) ---[ \t]*$", re.MULTILINE)
EXPECT = re.compile(r"(?P<code>[A-Z]\d{3}) (?P<file>\S+?):(?P<line>\d+)(?::(?P<col>\d+))?"
                    r"(?: (?P<term>[\w-]+))?(?: \[(?P<level>error|warn)\])?(?: ~ (?P<message>.+))?")
KEYS = {"title", "rules", "expect", "fix", "xfail"}


def parse(path: Path):
    parts = SECTION.split(path.read_text(encoding="utf-8"))
    head = YAML(typ="safe").load(parts[0]) or {}
    unknown = set(head) - KEYS
    assert not unknown, f"{path.name}: unknown keys {sorted(unknown)}"
    assert head.get("title"), f"{path.name}: needs a title"
    files, fixed = {}, {}
    for i in range(1, len(parts) - 1, 3):
        (fixed if parts[i] else files)[parts[i + 1]] = parts[i + 2].lstrip("\n")
    expect = []
    for line in head.get("expect") or []:
        m = EXPECT.fullmatch(str(line).strip())
        assert m, f"{path.name}: can't read expectation {line!r}"
        expect.append({**m.groupdict(), "raw": str(line).strip()})
    return head, files, fixed, expect


def show(d) -> str:
    return f"{d.code} {d.file}:{d.line}:{d.col}" + (f" {d.term}" if d.term else "") + f" [{d.level}]  # {d.message}"


def matches(e: dict, d) -> bool:
    return (e["code"] == d.code and e["file"] == d.file and int(e["line"]) == d.line
            and (e["col"] is None or int(e["col"]) == d.col) and (e["term"] is None or e["term"] == d.term)
            and (e["level"] is None or e["level"] == d.level) and (e["message"] is None or e["message"] in d.message))


def scenarios():
    for path in sorted(ROOT.rglob("*.txt")):
        head = YAML(typ="safe").load(SECTION.split(path.read_text(encoding="utf-8"))[0]) or {}
        marks = [pytest.mark.xfail(reason=head["xfail"], strict=True)] if head.get("xfail") else []
        yield pytest.param(path, id=path.relative_to(ROOT).with_suffix("").as_posix(), marks=marks)


def full(d) -> dict:
    return {"at": f"{d.file}:{d.line}:{d.col}", "code": d.code, "term": d.term, "level": d.level,
            "message": d.message, "details": d.details, "ways": d.ways, "fix": d.fix,
            "edits": [(e.start, e.end, e.replacement) for e in d.edits], "fingerprint": d.fingerprint}


@pytest.mark.parametrize("path", list(scenarios()))
def test_scenario(path, tmp_path, snapshot):
    """The expectations in the file are the intent; the snapshot pins the wording (`--snapshot-update`)."""
    head, files, fixed, expect = parse(path)
    write_project(tmp_path, files)
    facts = load(tmp_path / "wutt.yaml")
    config = facts.config.model_copy(update={"preview": True}) if head.get("rules") else facts.config
    select = [str(r) for r in head.get("rules") or []]
    settings = Settings(facts.rules, config, facts.config_path, facts.config_lines, select=select)
    result = run(facts, settings)

    unmatched = list(result.diagnostics)
    missing = []
    for e in expect:
        hit = next((d for d in unmatched if matches(e, d)), None)
        if hit is None:
            missing.append(e)
        else:
            unmatched.remove(hit)
    assert not missing and not unmatched, (
        f"{head['title']}\n  missing:    {[e['raw'] for e in missing]}\n"
        "  unexpected:\n" + "".join(f"    - {show(d)}\n" for d in unmatched)
        + "  all found:\n" + "".join(f"    - {show(d)}\n" for d in result.diagnostics))

    assert [full(d) for d in result.diagnostics] == snapshot

    if fixed:
        apply_fixes(facts, settings, result, unsafe=head.get("fix") == "unsafe", write=True)
        for rel, text in fixed.items():
            assert (tmp_path / rel).read_text(encoding="utf-8") == text, f"{rel} after fixing"
