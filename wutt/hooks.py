"""Claude Code hook adapter (ADR 0012). Reads the hook JSON on stdin.

Exit code 2 sends stderr to Claude. With exit code 0 nobody sees stderr, so a message for the user goes to
stdout as JSON, in `systemMessage`.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from .config import CONFIG_NAME, ConfigError, Settings, find_config, load_config
from .diagnostics import ERROR, Diagnostic, format_agent, plural
from .engine import run
from .facts import load
from .files import read_cache, write_cache
from .parse import HTML, MARKDOWN

SESSIONS = 20   # how many sessions to remember


def claude(event: str, stdin: str) -> int:
    try:
        data = json.loads(stdin or "{}")
    except json.JSONDecodeError:
        data = {}
    if not isinstance(data, dict):
        data = {}
    if event == "post-edit":
        return _post_edit(data)
    if event == "stop":
        return _stop(data)
    print(f"wutt: unknown hook event '{event}'", file=sys.stderr)
    return 1


def _cwd(data: dict) -> Path:
    return Path(data.get("cwd") or Path.cwd()).resolve()


def _check(config: Path) -> list[Diagnostic]:
    facts = load(config)
    return run(facts, Settings(facts.config, facts.config_path, facts.config_lines)).diagnostics


def _tell_user(message: str) -> int:
    print(json.dumps({"systemMessage": message}))
    return 0


# -- after an edit --------------------------------------------------------------------


def _post_edit(data: dict) -> int:
    raw = (data.get("tool_input") or {}).get("file_path")
    if not raw:
        return 0
    path = (_cwd(data) / str(raw).replace("\\", "/")).resolve()
    config = find_config(path.parent)   # from the file, not the session, so that an edit in a worktree is checked there
    if config is None:
        return 0  # not a wutt project
    root = config.parent
    try:
        if not _concerns_docs(path, config):
            return 0
        _remember(data, root)
        diags = _check(config)
    except ConfigError as e:
        if path == config or path.suffix.lower() in (*MARKDOWN, *HTML):
            print(f"wutt: {e}\nwutt can't check the docs until this is fixed.", file=sys.stderr)
            return 2
        return 0

    rel = path.relative_to(root).as_posix()
    seen = read_cache(root, "seen.json") or {}
    last_errors = read_cache(root, "errors.json")   # None on the first run: then old errors elsewhere aren't news
    here = [d for d in diags if d.file == rel]
    report = [d for d in here if d.level == ERROR or d.fingerprint not in set(seen.get(rel, []))]
    if last_errors is not None:
        report += [d for d in diags if d.file != rel and d.level == ERROR and d.fingerprint not in set(last_errors)]
    seen[rel] = [d.fingerprint for d in here]
    write_cache(root, "seen.json", seen)
    write_cache(root, "errors.json", [d.fingerprint for d in diags if d.level == ERROR])
    if not report:
        return 0
    print(_skill_hint(root, data) + format_agent(report), file=sys.stderr)
    return 2


def _concerns_docs(path: Path, config: Path) -> bool:
    """Whether an edited file is a page, a term entry or wutt.yaml. This runs after every edit, so it is cheap."""
    if path == config:
        return True
    cfg, _ = load_config(config)
    folders = [cfg.docs, *([cfg.glossary] if cfg.glossary else [])]
    return any((config.parent / f).resolve() in path.parents for f in folders)


def _skill_hint(root: Path, data: dict) -> str:
    """Name the skill in the first report of a session, if the project installed it."""
    session = data.get("session_id")
    if (not session or not (root / ".claude/skills/wutt/SKILL.md").is_file()
            or read_cache(root, "hint.json") == session):
        return ""
    write_cache(root, "hint.json", session)
    return ("wutt: the wutt skill explains these conventions and lists this project's terms; load it before "
            "writing more.\n")


# -- before the agent stops -------------------------------------------------------------


def _remember(data: dict, root: Path) -> None:
    """Note, in the project the session runs in, that this session edited the docs under `root`."""
    session = data.get("session_id")
    if not session:
        return
    home = find_config(_cwd(data))
    home = home.parent if home else root
    sessions = read_cache(home, "sessions.json") or {}
    roots = sessions.pop(session, [])
    sessions[session] = roots if str(root) in roots else [*roots, str(root)]
    write_cache(home, "sessions.json", dict(list(sessions.items())[-SESSIONS:]))


def _stop(data: dict) -> int:
    config = find_config(_cwd(data))
    if config is None:
        return 0
    home, session = config.parent, data.get("session_id")
    # Without a session ID, wutt can't tell who edited what, so it checks the project.
    roots = (read_cache(home, "sessions.json") or {}).get(session, []) if session else [str(home)]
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
