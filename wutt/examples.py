"""Executable rule examples (ADR 0009).

The fenced code blocks in a rule's docstring are its examples. A block's info string says what it
contains and what to expect:

- ```` ```markdown fail ```` or ```` ```html pass ````: one page, checked against EXAMPLE_GLOSSARY;
- ```` ```files fail ````: several files, each introduced by a line `--- path ---`. Giving any
  `docs/glossary/` file replaces the example glossary, and a `wutt.yaml` sets levels and options;
- an optional number after `fail` is the exact count of diagnostics expected.

Only the rule under test runs, unless the example's `wutt.yaml` turns on others.
"""

from __future__ import annotations

import re
import tempfile
from dataclasses import dataclass
from pathlib import Path

from .config import Layer, Setting, Settings
from .diagnostics import OFF, WARN, Diagnostic
from .rules import RuleSet, built_in

EXAMPLE_GLOSSARY = {
    "mem_channel": "name: memory channel\n"
                   "summary: One of the parallel lanes between the memory controller and the DRAM chips.\n"
                   "forms: [channel]\n",
    "mem_bank": "name: memory bank\n"
                "summary: A storage array inside a memory channel that serves one access at a time.\n"
                "forms:\n  - {text: bank, detect: always}\n",
    "dma_queue": "name: DMA queue\nsummary: The instruction queue that holds data-movement instructions.\n"
                 "reject: [IO queue]\n",
    "compute_queue": "name: compute queue\nsummary: The instruction queue that holds arithmetic instructions.\n",
    "tiler": "name: tiler\nsummary: The compiler pass that splits tensors into tiles.\n",
    "dma_kind": "name: kind\nsummary: The DMA instruction field that selects load, store or move.\n"
                "forms:\n  - {text: kind, code: only}\n",
    "dataflow_unit": "name: dataflow unit\nsummary: The old name for the arithmetic instruction queue.\n"
                     "deprecated: compute_queue\n",
}

FENCE = re.compile(r"^```(markdown|html|files)[ \t]+(fail|pass)(?:[ \t]+(\d+))?[ \t]*\n(.*?)^```[ \t]*$",
                   re.MULTILINE | re.DOTALL)
FILE = re.compile(r"^--- (\S+) ---[ \t]*$", re.MULTILINE)


@dataclass
class Example:
    expect: str               # "fail" or "pass"
    count: int | None
    files: dict[str, str]
    text: str


def examples(rule) -> list[Example]:
    out = []
    for m in FENCE.finditer(rule.doc()):
        lang, expect, count, body = m.groups()
        if lang == "markdown":
            files = {"docs/index.md": body}
        elif lang == "html":
            files = {"docs/index.html": body}
        else:
            parts = FILE.split(body)
            files = {parts[i]: parts[i + 1].lstrip("\n") for i in range(1, len(parts) - 1, 2)}
        out.append(Example(expect, int(count) if count else None, files, body))
    return out


def write_project(root: Path, files: dict[str, str]) -> None:
    """Write a scratch project. The example glossary is used unless `files` has glossary entries."""
    files = dict(files)
    if not any(p.startswith("docs/glossary/") for p in files):
        for term_id, text in EXAMPLE_GLOSSARY.items():
            files[f"docs/glossary/{term_id}.yaml"] = text
    files.setdefault("wutt.yaml", "version: 1\n")
    for rel, text in files.items():
        path = root / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    (root / "docs/glossary").mkdir(parents=True, exist_ok=True)


def run_example(rule, example: Example, rules: RuleSet | None = None) -> list[Diagnostic]:
    """Run one example in a scratch project and return the diagnostics of the rule under test.

    `rules` are those that the example may use, by default the built-in ones.
    """
    from .engine import run
    from .project import load

    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        write_project(root, example.files)
        facts = load(root / "wutt.yaml", use=rules or built_in())
        config = facts.config.model_copy(update={"preview": True})
        settings = Settings(facts.rules, config, facts.config_path, facts.config_lines,
                            base_layers=[Layer("example", [Setting("example", "all", OFF)])])
        if settings.level(rule) == OFF:
            settings.layers.append(Layer("example", [Setting("example", rule.code, WARN)]))
        return [d for d in run(facts, settings).diagnostics if d.code == rule.code]
