"""Project configuration (ADR 0009): how wutt reads the docs, and the level and options of every rule."""

from __future__ import annotations

import copy
import posixpath
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

import pathspec
import regex
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from . import yaml_files
from .diagnostics import LEVELS, OFF, WARN, Level
from .rules import Rule, RuleSet
from .time_limit import TOO_MUCH, TimeLimit

if TYPE_CHECKING:
    from .facts import Facts

CONFIG_NAME = "wutt.yaml"
PRESETS = Path(__file__).parent / "presets"
SAME_PATTERNS = 1.0   # seconds for the file patterns of one setting, beyond what ordinary ones take
LEFT_OUT = "--ignore"   # the source of a rule's level if only the command line turns it off


class CheckError(Exception):
    """wutt couldn't check the docs, and this says why."""


class ConfigError(CheckError):
    """The project's settings can't be used."""


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", populate_by_name=True)


class Matching(_Model):
    common_word_zipf: float = Field(3.0, alias="common-word-zipf")
    regex_timeout_ms: int = Field(50, alias="regex-timeout-ms")


class FixConfig(_Model):
    unfixable: list[str] = []


class Config(_Model):
    version: Literal[1] = 1
    docs: str = "docs"
    include: list[str] = ["**/*.md", "**/*.html"]
    exclude: list[str] = []
    glossary: str | None = None
    section_level: int = Field(2, alias="section-level", ge=1, le=6)
    term_style: Literal["link", "highlight"] = Field("link", alias="term-style")
    matching: Matching = Field(default_factory=lambda: Matching.model_validate({}))
    spine: dict[str, list[str]] = {}
    extends: list[str] = ["recommended"]
    preview: bool = False
    rules: dict[str, Any] = {}
    per_file_rules: dict[str, dict[str, Any]] = Field({}, alias="per-file-rules")
    plugins: list[str] = []
    fix: FixConfig = Field(default_factory=FixConfig)

    @field_validator("include", "exclude", "per_file_rules")
    @classmethod
    def _patterns(cls, patterns: Any) -> Any:
        for pattern in patterns:
            try:
                FilePatterns([pattern])
            except (ValueError, re.error):   # the second for a range such as [z-a]
                raise ValueError(f"'{pattern}' is not a pattern as in .gitignore") from None
        return patterns

    @property
    def docs_folder(self) -> str:
        return self.docs.rstrip("/")

    @property
    def glossary_folder(self) -> str:
        return (self.glossary or f"{self.docs}/glossary").rstrip("/")


class FilePatterns:
    """Patterns for files, written as in .gitignore."""

    def __init__(self, patterns: list[str]):
        self._spec = pathspec.GitIgnoreSpec.from_lines(patterns)
        time = TimeLimit(SAME_PATTERNS)
        for made in self._spec.patterns:
            if made.regex is not None:   # else it is a comment
                setattr(made, "regex", _FilePattern(made.regex.pattern, time))   # noqa: B010 (it isn't a `re.Pattern`)

    def match(self, doc_rel: str) -> bool:
        """Whether a page is among these patterns. `*.md` covers README.MD too, which is a page like any other."""
        stem, suffix = posixpath.splitext(doc_rel)
        return self._spec.match_file(doc_rel) or self._spec.match_file(stem + suffix.lower())


class _FilePattern:
    """The regular expression that a file pattern stands for. A few `*` in one can take hours on a long name, and
    Python's own expressions have no time limit."""

    def __init__(self, pattern: str, time: TimeLimit):
        self.pattern = pattern
        self._compiled = regex.compile(pattern)
        self._time = time

    def match(self, path: str) -> regex.Match | None:
        try:
            return self._time.run(self, self._compiled.match, path, SAME_PATTERNS)
        except TOO_MUCH:
            raise ConfigError(f"{CONFIG_NAME}: a pattern for files takes too long on '{path}'; use fewer `*` in "
                              "`include`, `exclude` and `per-file-rules`") from None

    search = match   # every one starts with ^, and it depends on the version of pathspec which of the two it calls


def find_config(start: Path) -> Path | None:
    for d in [start, *start.parents]:
        if (d / CONFIG_NAME).is_file():
            return d / CONFIG_NAME
    return None


def _load_yaml(path: Path) -> tuple[dict, dict[str, int]]:
    try:
        data, lines = yaml_files.load(path)
    except yaml_files.YamlError as e:
        raise ConfigError(f"{path.name}:{e.line}: YAML error: {e.problem}") from e
    if not isinstance(data or {}, dict):
        raise ConfigError(f"{path.name}:1: expected settings such as `docs: docs`, not a list or a single value")
    return data or {}, lines


def load_config(path: Path) -> tuple[Config, dict[str, int]]:
    data, lines = _load_yaml(path)
    try:
        return Config.model_validate(data), lines
    except ValidationError as e:
        problems = []
        for err in e.errors():
            key = str(err["loc"][0]) if err["loc"] else ""
            problems.append(f"{path.name}:{lines.get(key, 1)}: {'.'.join(map(str, err['loc']))}: "
                            + err["msg"].removeprefix("Value error, "))
        raise ConfigError("; ".join(problems)) from e


# -- rule settings ----------------------------------------------------------------


@dataclass
class Setting:
    source: str               # where the setting comes from, for `config show`
    selector: str
    level: Level | None
    options: dict = field(default_factory=dict)


@dataclass
class Layer:
    source: str
    entries: list[Setting]
    files: FilePatterns | None = None   # for per-file layers


def _level(value: Any) -> Any:
    """A YAML 1.1 habit: `off` written as false."""
    return OFF if value is False else value


def _entries(rules: RuleSet, source: str, table: dict, lines: dict[str, int], section: str) -> list[Setting]:
    out = []
    for selector, value in table.items():
        where = f"{source}:{lines.get(f'{section}.{selector}', '?')}"
        if not rules.resolve(selector):
            if rules.missing:
                continue   # it may be a rule of a plugin that didn't run
            raise ConfigError(f"{where}: '{selector}' is not a rule, rule name, category or 'all'")
        value = _level(value)
        if isinstance(value, str):
            if value not in LEVELS:
                raise ConfigError(f"{where}: '{value}' is not a level; use off, warn or error")
            out.append(Setting(where, selector, value))
        elif isinstance(value, dict):
            value = dict(value)
            level = _level(value.pop("level", None))
            if level is not None and level not in LEVELS:
                raise ConfigError(f"{where}: '{level}' is not a level; use off, warn or error")
            if value and rules.specificity(selector) < 2:
                raise ConfigError(f"{where}: options can only be set for one rule, not for '{selector}'")
            out.append(Setting(where, selector, level, value))
        else:
            raise ConfigError(f"{where}: expected a level or a mapping with `level` and options")
    return out


def _preset(name: str, base: Path, where: str) -> dict:
    path = PRESETS / f"{name}.yaml" if (PRESETS / f"{name}.yaml").is_file() else (base / name)
    if not path.is_file():
        builtin = sorted(p.stem for p in PRESETS.glob("*.yaml"))
        raise ConfigError(f"{where}: preset '{name}' not found; it is neither a built-in preset "
                          f"({', '.join(builtin)}) nor a file at {path}")
    data, lines = _load_yaml(path)
    return {"rules": data.get("rules") or {}, "lines": lines}


class Settings:
    """The level and options of every rule, per file."""

    def __init__(self, rules: RuleSet, config: Config, config_path: Path | None, lines: dict[str, int] | None = None,
                 select: list[str] | None = None, extend_select: list[str] | None = None,
                 ignore: list[str] | None = None, base_layers: list[Layer] | None = None):
        self.rules = rules
        self.config = config
        self.layers: list[Layer] = list(base_layers or [])
        base = config_path.parent if config_path else Path.cwd()
        lines = lines or {}
        src = config_path.name if config_path else "config"
        if base_layers is None:
            for name in config.extends:
                data = _preset(name, base, f"{src}:{lines.get('extends', '?')}")
                self.layers.append(Layer(f"preset {name}", _entries(rules, f"preset {name}", data["rules"],
                                                                     data["lines"], "rules")))
        self.layers.append(Layer(src, _entries(rules, src, config.rules, lines, "rules")))
        for glob, table in config.per_file_rules.items():
            spec = FilePatterns([glob])
            for k, v in table.items():
                if isinstance(v, dict):
                    where = f"{src}:{lines.get(f'per-file-rules.{glob}.{k}', '?')}"
                    raise ConfigError(f"{where}: per-file-rules take levels only; set options under `rules`")
            self.layers.append(Layer(f"{src} per-file-rules '{glob}'",
                                     _entries(rules, src, table, lines, f"per-file-rules.{glob}"), spec))
        for i, sel in enumerate(config.fix.unfixable):
            if not rules.resolve(sel) and not rules.missing:
                raise ConfigError(f"{src}:{lines.get(f'fix.unfixable.{i}', '?')}: '{sel}' is not a rule, rule name, "
                                  "category or 'all'")
        self.select, self.extend_select, self.ignore = select or [], extend_select or [], ignore or []
        for sel in [*self.select, *self.extend_select, *self.ignore]:
            if not rules.resolve(sel):
                raise ConfigError(f"command line: '{sel}' is not a rule, rule name, category or 'all'")
        for sel in [*self.select, *self.extend_select]:
            if problem := self._preview_problem(sel):
                raise ConfigError(f"command line: {problem}")
        self._options: dict[str, Any] = {}
        for rule in rules:   # now, so that a wrong value is found where other mistakes are
            self.options(rule)

    @classmethod
    def from_facts(cls, facts: Facts, select: list[str] | None = None, extend_select: list[str] | None = None,
                   ignore: list[str] | None = None) -> Settings:
        """The settings of the project that these facts are about."""
        return cls(facts.rules, facts.config, facts.config_path, facts.config_lines, select, extend_select, ignore)

    def without_select(self) -> Settings:
        """The same settings, but as if `--select` had only added its rules to those that run anyway."""
        other = copy.copy(self)
        other.select, other.extend_select = [], [*self.select, *self.extend_select]
        return other

    def _preview_problem(self, selector: str) -> str | None:
        """Why a rule that someone asked for by its code or name doesn't run, if it doesn't."""
        if self.config.preview or self.rules.specificity(selector) < 2:
            return None
        return next((f"{r.code} {r.name} is a preview rule, so it doesn't run. Set `preview: true` in {CONFIG_NAME} "
                     "to use it." for r in self.rules.resolve(selector) if r.status == "preview"), None)

    def not_run(self) -> list[str]:
        """The rules that the configuration turns on by their code or name and that don't run all the same."""
        asked = [e for layer in self.layers for e in layer.entries if e.level not in (None, OFF)]
        return [f"{e.source}: {problem}" for e in asked if (problem := self._preview_problem(e.selector))]

    def _base_level(self, rule: type[Rule], doc_rel: str | None) -> tuple[Level, str]:
        level, source = rule.default, "default"
        for layer in self.layers:
            if layer.files is not None and (doc_rel is None or not layer.files.match(doc_rel)):
                continue
            best = -1
            for e in layer.entries:
                specificity = self.rules.specificity(e.selector)
                if e.level is not None and specificity >= best and rule in self.rules.resolve(e.selector):
                    best, level, source = specificity, e.level, e.source
        return level, source

    def level(self, rule: type[Rule], doc_rel: str | None = None) -> Level:
        return self.explain(rule, doc_rel)[0]

    def explain(self, rule: type[Rule], doc_rel: str | None = None) -> tuple[Level, str]:
        if rule.status == "preview" and not self.config.preview:
            return OFF, "preview rule; set `preview: true` to run it"
        level, source = self._base_level(rule, doc_rel)

        def hit(sels):
            return any(rule in self.rules.resolve(s) for s in sels)
        if self.select and not hit(self.select):
            return OFF, "not in --select"
        if self.select and level == OFF:
            level, source = WARN, "--select"
        if self.extend_select and hit(self.extend_select) and level == OFF:
            level, source = WARN, "--extend-select"
        if level != OFF and hit(self.ignore):
            return OFF, LEFT_OUT
        return level, source

    def enabled_somewhere(self, rule: type[Rule], doc_rels: list[str]) -> bool:
        return any(self.level(rule, d) != OFF for d in [None, *doc_rels])

    def options(self, rule: type[Rule]):
        if rule.code not in self._options:
            merged: dict = {}
            where = "config"
            for layer in self.layers:
                if layer.files is not None:
                    continue
                for e in layer.entries:
                    if e.options and rule in self.rules.resolve(e.selector):
                        merged.update(e.options)
                        where = e.source
            try:
                self._options[rule.code] = rule.Options.model_validate(merged)
            except ValidationError as err:
                msg = "; ".join(f"{'.'.join(map(str, x['loc']))}: {x['msg']}" for x in err.errors())
                raise ConfigError(f"{where}: options for {rule.code} {rule.name}: {msg}") from err
        return self._options[rule.code]

    def unfixable(self, rule: type[Rule]) -> bool:
        return any(rule in self.rules.resolve(s) for s in self.config.fix.unfixable)
