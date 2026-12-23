"""What every rule says for its failing docstring examples: messages, details, ways out, fixes and fingerprints.

The wording is part of the interface, for people and for agents, so a change to it should be deliberate:
`pytest tests/test_rule_output.py --snapshot-update` records it, and the diff shows up in review.
"""

import pytest

from wutt import rules
from wutt.examples import examples, run_example

rules.load_builtin()
CASES = [(code, i, ex) for code, cls in sorted(rules.REGISTRY.items())
         for i, ex in enumerate(examples(cls), 1) if ex.expect == "fail"]


@pytest.mark.parametrize("code,i,example", CASES, ids=[f"{c}-{i}" for c, i, _ in CASES])
def test_rule_output(code, i, example, snapshot):
    found = run_example(rules.REGISTRY[code], example)
    assert [{"at": f"{d.file}:{d.line}:{d.col}", "term": d.term, "message": d.message, "details": d.details,
             "ways": d.ways, "fix": d.fix, "edits": [(e.start, e.end, e.replacement) for e in d.edits],
             "fingerprint": d.fingerprint} for d in found] == snapshot
