"""What `wutt init` writes into a project: the settings, the glossary folder, and an agent's hooks and skill."""

from __future__ import annotations

import json
from pathlib import Path

from . import files, skill
from .agents import Agent, HookEntry
from .config import CONFIG_NAME, Config, ConfigError, load_config
from .project import load

OLD_MATCHERS = ("Edit|Write", "apply_patch")   # what wutt 0.9 wrote, before the hooks saw shell commands


def create_config(root: Path, docs: str | None) -> bool:
    """Make sure that there are settings and a glossary folder. Returns whether the settings are new."""
    path = root / CONFIG_NAME
    is_new = not path.exists()
    if is_new:
        config = Config.model_validate({"docs": docs or "docs"})
        files.write(path, f"version: 1\ndocs: {config.docs}\n")
    else:
        config, _ = load_config(path)
        if docs is not None and docs != config.docs:
            raise ConfigError(f"{CONFIG_NAME} exists and its docs folder is '{config.docs}'; change it there")
    (root / config.glossary_folder).mkdir(parents=True, exist_ok=True)
    return is_new


def read_agent_settings(root: Path, agent: Agent) -> dict:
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


def install_hooks(root: Path, agent: Agent, settings: dict, wutt: str) -> None:
    """Add wutt's hooks to the agent's settings, next to those of others, and write them."""
    by_event = agent.hooks_by_event(settings)
    for wanted in agent.hooks:
        _add_hook(by_event.setdefault(wanted.event, []), agent, wanted, agent.hook_command(root, wutt))
    agent.allow_skill(settings)
    path = root / agent.settings_file
    path.parent.mkdir(exist_ok=True)
    files.write(path, json.dumps(settings, indent=2, ensure_ascii=False) + "\n")


def _add_hook(entries: list[dict], agent: Agent, wanted: HookEntry, wutt: str) -> None:
    arguments = f"hook {agent.name} --event {wanted.wutt_event}"
    hook = {"type": "command", "command": f"{wutt} {arguments}"}
    # An entry lists its hooks, except that Antigravity's entry without a matcher is the hook itself.
    ours = [(entry, h) for entry in entries for h in entry.get("hooks", [entry])
            if f"wutt {arguments}" in h.get("command", "")]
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
    skill.install(load(root / CONFIG_NAME), root / agent.skills, wutt)
    return True
