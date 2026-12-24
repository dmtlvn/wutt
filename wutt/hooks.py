"""The agent hooks (ADR 0012 and 0021). They read the hook's JSON on stdin.

Claude Code and Codex treat a hook's answer nearly alike. Exit code 2 sends stderr to the agent. With exit code 0
nobody sees stderr, so a message for the user goes to stdout as JSON, in `systemMessage`.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from . import review, watch
from .config import CONFIG_NAME, ConfigError, Settings, find_config, load_config
from .diagnostics import ERROR, Diagnostic, format_agent, plural
from .engine import run
from .facts import concerns_docs, load
from .files import read_cache, recall, remember, write_cache
from .parse import HTML, MARKDOWN
from .review import SESSIONS
from .skill import FOLDERS

SHELLS = ("Bash", "PowerShell")
COMMANDS = 50   # how many running commands to remember
UNKNOWN = 10.0  # how many seconds a command took if nothing says so
PATCHED = re.compile(r"^[ \t]*\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+)$", re.MULTILINE)


@dataclass(frozen=True)
class Agent:
    """What is different from one agent to the next."""
    skills: str                             # where its skills are, from the project
    edited: Callable[[dict], list[str]]     # the files that a tool call changed, from the hook's input
    report: Callable[[str], int]            # how to tell the agent something after an edit


def claude(event: str, stdin: str, ask: bool = True) -> int:
    return _run(event, stdin, Agent(FOLDERS["claude"], _edited_file, _block), ask)


def codex(event: str, stdin: str, ask: bool = True) -> int:
    return _run(event, stdin, Agent(FOLDERS["codex"], _patched_files, _add_context), ask)


def _run(event: str, stdin: str, agent: Agent, ask: bool) -> int:
    try:
        data = json.loads(stdin or "{}")
    except json.JSONDecodeError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    if event == "pre-shell":
        return _pre_shell(data)
    if event == "post-edit":
        return _post_edit(data, agent)
    if event == "stop":
        return _stop(data, ask)
    print(f"wutt: unknown hook event '{event}'", file=sys.stderr)
    return 1


def _edited_file(data: dict) -> list[str]:
    path = (data.get("tool_input") or {}).get("file_path")
    return [str(path)] if path else []


def _patched_files(data: dict) -> list[str]:
    """Codex edits files with `apply_patch`, and the hook gets the patch. One patch may change several files."""
    if data.get("tool_name") != "apply_patch":
        return []
    return [path.strip() for path in PATCHED.findall(str((data.get("tool_input") or {}).get("command") or ""))]


def _block(report: str) -> int:
    print(report, file=sys.stderr)
    return 2


def _add_context(report: str) -> int:
    """Exit code 2 would make Codex replace the result of the edit with the report, as if the edit had failed."""
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": report}}))
    return 0


def _cwd(data: dict) -> Path:
    return Path(data.get("cwd") or Path.cwd()).resolve()


def _check(config: Path) -> list[Diagnostic]:
    facts = load(config)
    return run(facts, Settings(facts.config, facts.config_path, facts.config_lines)).diagnostics


def _tell_user(message: str) -> int:
    print(json.dumps({"systemMessage": message}))
    return 0


# -- after an edit --------------------------------------------------------------------


def _post_edit(data: dict, agent: Agent) -> int:
    edited: dict[Path, list[Path]] = {}
    since = watch.now()
    if data.get("tool_name") in SHELLS:
        since = _started(data)
        edited = _after_command(data, since)
    for raw in agent.edited(data):
        path = (_cwd(data) / raw.replace("\\", "/")).resolve()
        config = find_config(path.parent)   # from the file, not the session, so an edit in a worktree is checked there
        if config is not None:              # otherwise it isn't a wutt project
            edited.setdefault(config, []).append(path)
    reports = [_check_edit(data, config, paths, since) for config, paths in edited.items()]
    text = "\n".join(r for r in reports if r)
    if not text:
        return 0
    return agent.report(_skill_hint(data, next(iter(edited)).parent, agent) + text)


def _check_edit(data: dict, config: Path, paths: list[Path], since: float) -> str:
    """What an agent should hear after it changed these files of one project."""
    root = config.parent
    try:
        settings, _ = load_config(config)
        docs = [p for p in paths if p == config or (root in p.parents and concerns_docs(p, root, settings))]
        if not docs:
            return ""
        rels = [p.relative_to(root).as_posix() for p in docs]
        _remember(data, root)
        if data.get("session_id"):
            pages = [p for p in docs if p.suffix.lower() in (*MARKDOWN, *HTML)]
            review.note(root, data["session_id"], [p for p in pages if p.is_file()],
                        [p for p in pages if not p.exists()], since)
        watch.answered_for(root, paths)
        diags = _check(config)
    except ConfigError as e:
        if any(p == config or p.suffix.lower() in (*MARKDOWN, *HTML) for p in paths):
            return f"wutt: {e}\nwutt can't check the docs until this is fixed."
        return ""

    seen = read_cache(root, "seen.json") or {}
    last_errors = read_cache(root, "errors.json")   # None on the first run: then old errors elsewhere aren't news
    report = [d for d in diags if d.file in rels and (d.level == ERROR or d.fingerprint not in seen.get(d.file, []))]
    if last_errors is not None:
        report += [d for d in diags if d.file not in rels and d.level == ERROR and d.fingerprint not in last_errors]
    for rel in rels:
        seen[rel] = [d.fingerprint for d in diags if d.file == rel]
    write_cache(root, "seen.json", seen)
    write_cache(root, "errors.json", [d.fingerprint for d in diags if d.level == ERROR])
    return format_agent(report) if report else ""


def _pre_shell(data: dict) -> int:
    """Note when a command starts, for an agent that doesn't say afterwards how long it ran."""
    config = find_config(_cwd(data))
    if config is not None and data.get("tool_use_id"):
        remember(config.parent, "commands.json", data["tool_use_id"], watch.now(), COMMANDS)
    return 0


def _started(data: dict) -> float:
    """When the shell command started that has just ended."""
    config = find_config(_cwd(data))
    noted = recall(config.parent, "commands.json", data.get("tool_use_id")) if config else None
    if noted is not None:
        return noted
    took = data.get("duration_ms")
    return watch.now() - watch.LAG - (took / 1000 if isinstance(took, int | float) else UNKNOWN)


def _after_command(data: dict, since: float) -> dict[Path, list[Path]]:
    """The files of each project that changed while a shell command of this session ran."""
    home = find_config(_cwd(data))
    if home is None:
        return {}
    command = str((data.get("tool_input") or {}).get("command") or "")
    checked = _checked(home.parent, data.get("session_id"))
    changed = {}
    for root in dict.fromkeys([home.parent, *map(Path, checked)]):
        if (root / CONFIG_NAME).is_file():     # otherwise it was a worktree that is gone
            # What this session has already heard about is no news, even if it happened a moment ago.
            paths = watch.changed_since(root, max(since, checked.get(str(root), 0)), command)
            if paths:
                changed[root / CONFIG_NAME] = paths
    return changed


def _skill_hint(data: dict, root: Path, agent: Agent) -> str:
    """Name the skill in the first report of a session, if the project installed it."""
    session = data.get("session_id")
    if (not session or not (root / agent.skills / "wutt/SKILL.md").is_file()
            or read_cache(root, "hint.json") == session):
        return ""
    write_cache(root, "hint.json", session)
    return ("wutt: the wutt skill explains these conventions and lists this project's terms; load it before "
            "writing more.\n")


# -- before the agent stops -------------------------------------------------------------


def _checked(home: Path, session: str | None) -> dict[str, float]:
    """The projects whose docs this session edited, and when wutt last checked each because of that."""
    return recall(home, "sessions.json", session) or {}


def _remember(data: dict, root: Path) -> None:
    """Note, in the project the session runs in, that this session edited the docs under `root`."""
    session = data.get("session_id")
    if not session:
        return
    home = find_config(_cwd(data))
    home = home.parent if home else root
    remember(home, "sessions.json", session, {**_checked(home, session), str(root): watch.now()}, SESSIONS)


def _stop(data: dict, ask: bool) -> int:
    config = find_config(_cwd(data))
    if config is None:
        return 0
    home, session = config.parent, data.get("session_id")
    # Without a session ID, wutt can't tell who edited what, so it checks the project.
    roots = _checked(home, session) if session else [str(home)]
    code, reports, told = 0, [], []
    for root in map(Path, roots):
        if not (root / CONFIG_NAME).is_file():
            continue   # a worktree that is gone
        try:
            errors = [d for d in _check(root / CONFIG_NAME) if d.level == ERROR]
        except ConfigError as e:
            told.append(f"wutt couldn't check the docs: {e}")
            continue
        fingerprints = sorted(d.fingerprint for d in errors)
        previous = read_cache(root, "stop.json")
        write_cache(root, "stop.json", fingerprints)
        if not errors:
            question = review.ask(root, session, bool(data.get("stop_hook_active"))) if ask and session else ""
            if question:
                code = 2
                reports.append(question)
            continue
        if data.get("stop_hook_active") and previous == fingerprints:
            told.append(f"wutt let the agent stop although {plural(len(errors), 'error')} "
                        f"{'remains' if len(errors) == 1 else 'remain'}, because its last attempt changed none of "
                        f"them:\n{format_agent(errors)}")
            continue
        code = 2
        reports.append(f"wutt: the docs have {plural(len(errors), 'error')} from rules this project made mandatory. "
                       "Fix them before finishing. If a rule can't be satisfied without making the docs worse, stop "
                       f"and say why instead of working around it.\n{format_agent(errors)}")
    if code:
        print("\n".join(reports), file=sys.stderr)
        return code
    return _tell_user("\n".join(told)) if told else 0
