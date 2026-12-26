"""JSON Schemas of the files that people write, with which an editor can check and complete them."""

from __future__ import annotations

from typing import Any

from .config import Config
from .diagnostics import LEVELS
from .glossary import Entry
from .rules import Rule, RuleSet

DIALECT = "https://json-schema.org/draft/2020-12/schema"
LEVEL = {"$ref": "#/$defs/level"}


def entry() -> dict[str, Any]:
    """The schema of a term entry."""
    return {"$schema": DIALECT, **Entry.model_json_schema()}


def config(rules: RuleSet) -> dict[str, Any]:
    """The schema of wutt.yaml for a project with these rules."""
    schema = {"$schema": DIALECT, **Config.model_json_schema(by_alias=True)}
    defs = schema.setdefault("$defs", {})
    defs["level"] = {"enum": [*LEVELS, False], "description": "`false` is how older YAML reads `off`."}
    several = {"anyOf": [LEVEL, {"type": "object", "properties": {"level": LEVEL}, "additionalProperties": False}]}
    selectors: dict[str, Any] = {"all": several}
    for rule in rules:
        selectors[rule.category()] = several
        selectors[rule.code] = selectors[rule.name] = {"$ref": f"#/$defs/{rule.code}"}
        defs |= _rule(rule)
    settings = schema["properties"]
    settings["rules"] |= {"properties": selectors, "additionalProperties": False}
    settings["per-file-rules"]["additionalProperties"] = {
        "type": "object", "properties": dict.fromkeys(selectors, LEVEL), "additionalProperties": False}
    defs["FixConfig"]["properties"]["unfixable"]["items"] = {"enum": list(selectors)}
    return schema


def _rule(rule: type[Rule]) -> dict[str, Any]:
    """The definitions for one rule: its level, or a mapping with its options, and the types that these use."""
    options = rule.Options.model_json_schema(by_alias=True, ref_template=f"#/$defs/{rule.code}-{{model}}")
    types = {f"{rule.code}-{name}": s for name, s in options.pop("$defs", {}).items()}
    options["properties"] = {"level": LEVEL, **options.get("properties", {})}
    return {rule.code: {"description": rule.summary(), "anyOf": [LEVEL, options]}, **types}
