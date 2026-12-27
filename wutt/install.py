"""What `wutt init` writes into a project: the settings, the glossary folder, and an agent's hooks and skill."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import files, skill
from .agents import Agent, HookEntry, part
from .config import CONFIG_NAME, Config, ConfigError, load_config
from .project import load, make_sure_it_stays
from .rules import built_in

OLD_MATCHERS = ("Edit|Write", "apply_patch")   # what wutt 0.9 wrote, before the hooks saw shell commands


def create_config(root: Path, docs: str | None) -> bool:
    """Make sure that there are settings and a glossary folder. Returns whether the settings are new."""
    path = root / CONFIG_NAME
    is_new = not path.exists()
    if is_new:
        make_sure_it_stays(path, root)
        config = Config.model_validate({"docs": docs or "docs"})
        files.write(path, f"version: 1\ndocs: {config.docs}\n")
    else:
        config, _ = load_config(path)
        if docs is not None and docs != config.docs:
            raise ConfigError(f"{CONFIG_NAME} exists and its docs folder is '{config.docs}'; change it there")
    make_sure_it_stays(root / config.glossary_folder, root, config)
    (root / config.glossary_folder).mkdir(parents=True, exist_ok=True)
    return is_new


def settings_with_hooks(root: Path, agent: Agent, wutt: str) -> dict:
    """The agent's settings, with wutt's hooks next to those of others."""
    for path in (root / agent.settings_file, skill.path_in(root / agent.skills)):
        make_sure_it_stays(path, root)
    settings = _read_agent_settings(root, agent)
    try:
        by_event = agent.hooks_by_event(settings)
        for wanted in agent.hooks:
            _add_hook(part(by_event, wanted.event, list), agent, wanted, agent.hook_command(root, wutt))
        agent.allow_skill(settings)
    except ConfigError as e:
        raise ConfigError(f"{agent.settings_file}: {e}, so wutt can't add its hooks") from None
    return settings


def _read_agent_settings(root: Path, agent: Agent) -> dict:
    path = root / agent.settings_file
    if not path.is_file():
        return {}
    try:
        settings = json.loads(files.read(path))
    except ValueError as e:
        raise ConfigError(f"{agent.settings_file} isn't plain JSON, so wutt can't add its hooks: {e}") from e
    if not isinstance(settings, dict):
        raise ConfigError(f"{agent.settings_file} isn't a JSON object, so wutt can't add its hooks")
    return settings


def write_agent_settings(root: Path, agent: Agent, settings: dict) -> None:
    path = root / agent.settings_file
    path.parent.mkdir(exist_ok=True)
    files.write(path, json.dumps(settings, indent=2, ensure_ascii=False) + "\n")


def _hooks_in(entry: Any) -> list[dict]:
    """The hooks of an entry, except that Antigravity's entry without a matcher is the hook itself.

    Leaves out what isn't a hook. That can't be wutt's, and it is up to the agent to complain about it.
    """
    found = entry.get("hooks", [entry]) if isinstance(entry, dict) else None
    return [h for h in found if isinstance(h, dict)] if isinstance(found, list) else []


def _add_hook(entries: list, agent: Agent, wanted: HookEntry, wutt: str) -> None:
    hook = {"type": "command", "command": f"{wutt} hook {agent.name} --event {wanted.wutt_event}"}
    ours = [(entry, h) for entry in entries for h in _hooks_in(entry)
            if agent.runs_wutt(str(h.get("command")), wanted.wutt_event)]
    outdated = [(entry, h) for entry, h in ours if entry.get("matcher") in OLD_MATCHERS]
    for entry, old in outdated:   # the user may have other hooks in this entry, so take only ours out
        hook = old                # with what the user changed in it, such as a time limit
        entry["hooks"].remove(old)
        if not entry["hooks"]:
            entries.remove(entry)
    if outdated or not ours:
        entries.append(agent.settings_entry(wanted.matcher, hook))


def install_skill(root: Path, agent: Agent, wutt: str) -> bool:
    """Write the skill, unless there is a copy, which the user may have changed. Returns whether it wrote one."""
    if skill.path_in(root / agent.skills).exists():
        return False
    skill.install(load(root / CONFIG_NAME, use=built_in()), root / agent.skills, wutt)
    return True
