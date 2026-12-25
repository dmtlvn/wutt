"""JSON Schemas of the files that people write, with which an editor can check and complete them."""

from __future__ import annotations

from typing import Any

from . import rules as registry
from .config import Config
from .diagnostics import LEVELS
from .glossary import Entry

DIALECT = "https://json-schema.org/draft/2020-12/schema"
LEVEL = {"$ref": "#/$defs/level"}


def entry() -> dict[str, Any]:
    """The schema of a term entry."""
    return {"$schema": DIALECT, **Entry.model_json_schema()}


def config() -> dict[str, Any]:
    """The schema of wutt.yaml, with every rule that is loaded."""
    schema = {"$schema": DIALECT, **Config.model_json_schema(by_alias=True)}
    defs = schema.setdefault("$defs", {})
    defs["level"] = {"enum": [*LEVELS, False], "description": "`false` is how older YAML reads `off`."}
    several = {"anyOf": [LEVEL, {"type": "object", "properties": {"level": LEVEL}, "additionalProperties": False}]}
    rules: dict[str, Any] = {"all": several}
    for rule in registry.catalogue():
        rules[rule.category()] = several
        rules[rule.code] = rules[rule.name] = {"$ref": f"#/$defs/{rule.code}"}
        defs |= _rule(rule)
    settings = schema["properties"]
    settings["rules"] |= {"properties": rules, "additionalProperties": False}
    settings["per-file-rules"]["additionalProperties"] = {
        "type": "object", "properties": dict.fromkeys(rules, LEVEL), "additionalProperties": False}
    return schema


def _rule(rule: type[registry.Rule]) -> dict[str, Any]:
    """The definitions for one rule: its level, or a mapping with its options, and the types that these use."""
    options = rule.Options.model_json_schema(by_alias=True, ref_template=f"#/$defs/{rule.code}-{{model}}")
    types = {f"{rule.code}-{name}": s for name, s in options.pop("$defs", {}).items()}
    options["properties"] = {"level": LEVEL, **options.get("properties", {})}
    return {rule.code: {"description": rule.summary(), "anyOf": [LEVEL, options]}, **types}
