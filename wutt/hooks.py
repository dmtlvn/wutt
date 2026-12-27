"""The agent hooks (ADR 0012 and 0039). They read the hook's JSON on stdin.

This module decides what to say, which is the same for every agent. `agents.py` knows how each one is told.
"""

from __future__ import annotations

import contextlib
import json
import sys
from pathlib import Path

from . import review, watch
from .agents import MAX_SESSIONS, Agent, HookCall
from .config import CONFIG_NAME, CheckError, Settings, find_config, load_config
from .diagnostics import ERROR, Diagnostic, format_agent, plural
from .engine import run
from .files import CACHE, place_of, read_cache, recall, remember, write_cache
from .parse import is_page_name
from .project import docs_behind, load
from .skill import path_in
from .text import LONGEST, one_line

MAX_COMMANDS = 50          # how many running commands to remember
DEFAULT_SECONDS = 10.0     # how long a command took if nothing says so


def answer(agent: Agent, event: str, stdin: str, ask: bool = True) -> int:
    """Run a hook and return its exit code. `ask` allows the question about new terms."""
    data = _json_object(stdin)
    call = agent.read_basics(data)   # enough for an answer if wutt can't read the rest
    if event == "pre-shell":
        with contextlib.suppress(Exception):   # the command must run in any case, and the hook after it reports a bug
            _before_command(agent.read(data))
        return agent.before_command()
    if event == "post-edit":
        try:
            call = agent.read(data)
            report = _after_edit(call, agent)
        except Exception as e:
            report = _once(call, f"wutt: {_problem(e)}\nSo wutt didn't check this change. Tell the user, and go on.")
        return agent.after_edit(call, report)
    if event == "stop":
        try:
            call = agent.read(data)
            hold, tell = _at_stop(call, ask) if call.may_hold else ("", "")
        except Exception as e:
            hold, tell = "", f"wutt couldn't check the docs: {_problem(e)}"
        return agent.at_stop(call, hold, tell)
    print(f"wutt: unknown hook event '{event}'", file=sys.stderr)
    return 1


def _problem(e: Exception) -> str:
    """Why there was no check. An error that nobody foresaw is wutt's own (ADR 0026)."""
    return one_line(str(e) if isinstance(e, CheckError) else f"wutt itself failed: {type(e).__name__}: {e}", LONGEST)


def _once(call: HookCall, text: str, name: str = "failed") -> str:
    """A text that a session needs to hear only once, or nothing if it has. Each `name` has a last text of its own."""
    config = find_config(call.cwd)
    if config is None or not call.session:
        return text
    if recall(config.parent, name, call.session, str) == text:
        return ""
    remember(config.parent, name, call.session, text, MAX_SESSIONS)
    return text


def _json_object(text: str) -> dict:
    try:
        data = json.loads(text or "{}")
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _check(config: Path) -> tuple[list[Diagnostic], tuple[str, ...]]:
    """What is wrong in the docs, and why plugins didn't run if the user hasn't registered them (ADR 0044)."""
    facts = load(config, skip_unregistered=True)
    return run(facts, Settings.from_facts(facts)).diagnostics, facts.rules.missing


# -- after an edit --------------------------------------------------------------------


def _after_edit(call: HookCall, agent: Agent) -> str:
    """What the agent should hear after a tool call."""
    edited: dict[Path, list[Path]] = {}
    since = watch.now()
    if call.command is not None:
        since = _command_started(call)
        edited = _changed_by_command(call, since)
    for name in call.edited:
        path = place_of(call.cwd / name.replace("\\", "/"))
        config = find_config(path.parent)   # from the file, not the session, so an edit in a worktree is checked there
        if config is not None:              # otherwise it isn't a wutt project
            edited.setdefault(config, []).append(path)
    reports = [_check_edit(call, config, paths, since) for config, paths in edited.items()]
    text = "\n".join(r for r in reports if r)
    return _skill_hint(call, next(iter(edited)).parent, agent) + text if text else ""


def _check_edit(call: HookCall, config: Path, paths: list[Path], since: float) -> str:
    """What an agent should hear after it changed these files of one project."""
    root = config.parent
    docs: list[Path] = []
    try:
        settings, _ = load_config(config)
        inside = [p for p in paths if root in p.parents]
        found = [q for p in inside for q in ([p] if p == config else docs_behind(p, root, settings))]
        docs = [p for p in dict.fromkeys(found) if root in p.parents]
        if not docs:
            return ""
        rels = [p.relative_to(root).as_posix() for p in docs]
        _note_edited(call, root)
        if call.session:
            pages = [p for p in docs if is_page_name(p.name)]
            review.note(root, call.session, [p for p in pages if p.is_file()],
                        [p for p in pages if not p.exists()], since)
        watch.answered_for(root, docs)
        diags, _ = _check(config)   # the user hears of the plugins when the agent stops
    except CheckError as e:
        if docs or any(p == config or is_page_name(p.name) for p in paths):
            _note_edited(call, root)   # so that the user hears of it if the agent leaves it like this
            return f"wutt: {_problem(e)}\nwutt can't check the docs until this is fixed."
        return ""

    seen = read_cache(root, "seen.json", dict[str, list[str]]) or {}
    last_errors = read_cache(root, "errors.json", list[str])   # None on the first run: old errors elsewhere aren't news
    report = [d for d in diags if d.file in rels and (d.level == ERROR or d.fingerprint not in seen.get(d.file, []))]
    if last_errors is not None:
        report += [d for d in diags if d.file not in rels and d.level == ERROR and d.fingerprint not in last_errors]
    for rel in rels:
        seen[rel] = [d.fingerprint for d in diags if d.file == rel]
    write_cache(root, "seen.json", seen)
    write_cache(root, "errors.json", [d.fingerprint for d in diags if d.level == ERROR])
    return format_agent(report) if report else ""


def _before_command(call: HookCall) -> None:
    """Note when a command starts, for an agent that doesn't say afterwards how long it ran."""
    config = find_config(call.cwd)
    if config is not None and call.command_id:
        remember(config.parent, "commands", call.command_id, watch.now(), MAX_COMMANDS)


def _command_started(call: HookCall) -> float:
    """When the shell command started that has just ended."""
    config = find_config(call.cwd)
    noted = recall(config.parent, "commands", call.command_id, float) if config else None
    if noted is not None:
        return noted
    return watch.now() - watch.MAX_DELAY - (DEFAULT_SECONDS if call.seconds is None else call.seconds)


def _changed_by_command(call: HookCall, since: float) -> dict[Path, list[Path]]:
    """The files of each project that changed while a shell command of this session ran."""
    home = find_config(call.cwd)
    if home is None:
        return {}
    last_checks = _last_checks(home.parent, call.session)
    changed = {}
    for root in dict.fromkeys([home.parent, *map(Path, last_checks)]):
        if (root / CONFIG_NAME).is_file():     # otherwise it was a worktree that is gone
            # What this session has already heard about is no news, even if it happened a moment ago.
            paths = watch.changed_since(root, max(since, last_checks.get(str(root), 0)), call.command or "")
            if paths:
                changed[root / CONFIG_NAME] = paths
    return changed


def _skill_hint(call: HookCall, root: Path, agent: Agent) -> str:
    """Name the skill in the first report of a session, if the project installed it."""
    if (not call.session or not path_in(root / agent.skills).is_file()
            or recall(root, "hinted", call.session, bool)
            or not remember(root, "hinted", call.session, True, MAX_SESSIONS)):   # else it would be in every report
        return ""
    return ("wutt: the wutt skill explains these conventions and lists this project's terms; load it before "
            "writing more.\n")


# -- before the agent stops -------------------------------------------------------------


def _last_checks(home: Path, session: str | None) -> dict[str, float]:
    """The projects whose docs this session edited, and when wutt last checked each because of that."""
    return recall(home, "sessions", session, dict[str, float]) or {}


def _note_edited(call: HookCall, root: Path) -> None:
    """Note, in the project the session runs in, that this session edited the docs under `root`."""
    if not call.session:
        return
    config = find_config(call.cwd)
    home = config.parent if config else root
    checks = {**_last_checks(home, call.session), str(root): watch.now()}
    remember(home, "sessions", call.session, checks, MAX_SESSIONS)


def _errors_of_nobody(config: Path) -> str:
    """What the user should hear when wutt can't remember which sessions changed the docs."""
    errors = [d for d in _check(config)[0] if d.level == ERROR]
    if not errors:
        return ""
    which = "error" if len(errors) == 1 else f"{len(errors)} errors"
    return (f"wutt can't write to {CACHE}, so it doesn't know whether this session made the following {which} and "
            f"didn't hold the agent.\n{format_agent(errors)}")


def _at_stop(call: HookCall, ask: bool) -> tuple[str, str]:
    """Why the agent can't stop yet, and what the user should hear if it can. Both may be empty."""
    config = find_config(call.cwd)
    if config is None:
        return "", ""
    home = config.parent
    if call.session and not write_cache(home, "writable.json", True):
        return "", _errors_of_nobody(config)
    # Without a session ID, wutt can't tell who edited what, so it checks the project.
    roots = _last_checks(home, call.session) if call.session else [str(home)]
    reports, told, missing = [], [], []
    for root in map(Path, roots):
        if not (root / CONFIG_NAME).is_file():
            continue   # a worktree that is gone
        try:
            diags, left_out = _check(root / CONFIG_NAME)
        except Exception as e:   # the agent can't always repair this, so it isn't held
            told.append(f"wutt couldn't check the docs: {_problem(e)}")
            continue
        if left_out:
            missing.append(one_line(f"wutt checked the docs in {root} without some of the project's own rules. "
                                    + " ".join(left_out)))
        errors = [d for d in diags if d.level == ERROR]
        fingerprints = sorted(d.fingerprint for d in errors)
        previous = recall(root, "held", call.session or "", list[str])
        noted = remember(root, "held", call.session or "", fingerprints, MAX_SESSIONS)
        if not errors:
            question = review.ask(root, call.session, call.held_before) if ask and call.session else ""
            if question:
                reports.append(question)
            continue
        if call.held_before and (previous == fingerprints or not noted):   # else nothing would end this
            told.append(f"wutt let the agent stop although {plural(len(errors), 'error')} "
                        f"{'remains' if len(errors) == 1 else 'remain'}, because its last attempt changed none of "
                        f"them:\n{format_agent(errors)}")
            continue
        reports.append(f"wutt: the docs have {plural(len(errors), 'error')} from rules this project made mandatory. "
                       "Fix them before finishing. If a rule can't be satisfied without making the docs worse, stop "
                       f"and say why instead of working around it.\n{format_agent(errors)}")
    if missing and not reports:   # the user hears nothing while the agent is held
        told.append(_once(call, "\n".join(missing), "missing"))
    return "\n".join(reports), "\n".join(t for t in told if t)
