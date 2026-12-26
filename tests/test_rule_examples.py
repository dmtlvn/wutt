"""Every rule's docstring examples are its tests (ADR 0033)."""

import pytest

from wutt import rules
from wutt.examples import examples, run_example

R = rules.built_in()
CASES = [(code, i, ex) for code, cls in sorted((r.code, r) for r in R) for i, ex in enumerate(examples(cls))]


@pytest.mark.parametrize("code,i,example", CASES, ids=[f"{c}-{i}-{e.expect}" for c, i, e in CASES])
def test_example(code, i, example):
    found = run_example(R[code], example)
    if example.expect == "pass":
        assert found == [], [d.message for d in found]
    elif example.count is not None:
        assert len(found) == example.count, [d.message for d in found]
    else:
        assert found, f"{code} didn't fire on:\n{example.text}"


@pytest.mark.parametrize("code", sorted(r.code for r in R))
def test_every_rule_has_examples_and_docs(code):
    cls = R[code]
    kinds = {e.expect for e in examples(cls)}
    assert kinds == {"fail", "pass"}, f"{code} needs at least one fail and one pass example"
    assert cls.summary() and "## Why" in cls.doc()
    assert cls.default in ("off", "warn", "error") and cls.fix in (None, "safe", "unsafe")
