"""The JSON Schemas that `wutt config schema` prints. An editor uses them to check and complete the files."""

import json

from wutt import rules, schema


def accepts(schema, value, root=None):
    """Whether a value fits a schema, for the few keywords that these schemas use."""
    root = root or schema
    if "$ref" in schema:
        return accepts(root["$defs"][schema["$ref"].removeprefix("#/$defs/")], value, root)
    if "anyOf" in schema:
        return any(accepts(s, value, root) for s in schema["anyOf"])
    if "allOf" in schema:   # pydantic 2.6 writes an option with a type of its own like this
        return all(accepts(s, value, root) for s in schema["allOf"])
    if "enum" in schema:
        return any(value == e and type(value) is type(e) for e in schema["enum"])
    if "const" in schema:
        return value == schema["const"]
    kind = {"string": str, "boolean": bool, "integer": int, "number": (int, float), "array": list, "object": dict,
            "null": type(None)}[schema["type"]]
    if not isinstance(value, kind) or (isinstance(value, bool) and schema["type"] != "boolean"):
        return False
    if isinstance(value, list):
        return all(accepts(schema.get("items", {"type": "object"}), v, root) for v in value)
    if isinstance(value, dict):
        known, other = schema.get("properties", {}), schema.get("additionalProperties", True)
        return set(schema.get("required", [])) <= set(value) and all(
            accepts(known[k], v, root) if k in known else other is True or (other and accepts(other, v, root))
            for k, v in value.items())
    return True


def test_the_schema_of_the_settings_knows_every_rule():
    """An earlier version accepted anything under `rules`."""
    s = schema.config(rules.built_in())
    for good in ({}, {"version": 1, "docs": "docs", "term-style": "link", "matching": {"common-word-zipf": 3.5}},
                 {"rules": {"O101": "error", "undefined-term": "off", "H": "warn", "all": {"level": "warn"}, "D102": False}},
                 {"rules": {"H101": {"level": "warn", "scope": "section"}, "indirect-introduction": {"max-depth": 2}}},
                 {"rules": {"O101": {"level": False}}, "fix": {"unfixable": ["V101", "rejected-form", "H"]}},
                 {"per-file-rules": {"log/**": {"O": "off", "V101": "warn"}}, "extends": ["strict"]}):
        assert accepts(s, good), good
    for bad in ({"rulez": {}}, {"fix": {"unfixable": ["rejected-from"]}}, {"rules": {"O101": "eror"}}, {"rules": {"O999": "warn"}}, {"rules": {"O101": True}},
                {"rules": {"H101": {"scope": "chapter"}}}, {"rules": {"H101": {"scop": "page"}}},
                {"rules": {"H": {"scope": "page"}}}, {"per-file-rules": {"log/**": {"H101": {"scope": "page"}}}}):
        assert not accepts(s, bad), bad


def test_the_schema_of_an_entry_accepts_plain_forms():
    """An earlier version accepted only mappings, although a plain string is the usual way to write a form."""
    s = schema.entry()
    entry = {"name": "tiler", "summary": "Splits tensors."}
    assert accepts(s, entry | {"forms": ["splitter", {"text": "tile pass", "plural": False}], "reject": ["slicer"]})
    assert not accepts(s, entry | {"forms": [3]}) and not accepts(s, {"name": "tiler"})


def test_the_schema_includes_the_rules_of_the_project(repo):
    repo.write("wutt.yaml", "version: 1\nplugins: [tools/plugin.py]\n")
    repo.write("tools/plugin.py", '''
        from enum import Enum

        from wutt.rules import Rule, RuleOptions, rule

        class Where(Enum):
            here = "here"

        @rule("LOCAL905", "of-this-project", "warn")
        class OfThisProject(Rule):
            """A rule with an option that has a type of its own."""

            class Options(RuleOptions):
                look_in: Where = Where.here
        ''')
    s = json.loads(repo.cli("config", "schema").output)
    assert accepts(s, {"rules": {"of-this-project": {"look-in": "here"}}})
    assert not accepts(s, {"rules": {"LOCAL905": {"look-in": "there"}}})
