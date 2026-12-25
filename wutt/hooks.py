"""The agent hooks (ADR 0012, 0021 and 0025). They read the hook's JSON on stdin.

What to say is the same for every agent; an adapter knows how. Claude Code and Codex treat a hook's answer nearly
alike: exit code 2 sends stderr to the agent, and with exit code 0 nobody sees stderr, so a message for the user goes
to stdout as JSON, in `systemMessage`. Antigravity reads only JSON on stdout.
"""

from __future__ import annotations

import json
import re
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from . import review, watch
from .config import CONFIG_NAME, CheckError, Settings, find_config, load_config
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
FINISHED = ("NO_TOOL_CALL", "TERMINAL_STEP_TYPE")   # why Antigravity stops if the agent itself is done


@dataclass(frozen=True)
class Agent:
    """What is different from one agent to the next. Both answers may be empty."""
    skills: str                                  # where its skills are, from the project
    edited: Callable[[dict], list[str]]          # the files that a tool call changed, from the hook's input
    after_edit: Callable[[dict, str], int]       # tell the agent this report
    at_stop: Callable[[dict, str, str], int]     # hold the agent for this reason, or tell the user this


def _run(event: str, data: dict, agent: Agent, ask: bool) -> int:
    if event == "pre-shell":
        _pre_shell(data)
        return 0
    if event == "post-edit":
        try:
            report = _post_edit(data, agent)
        except Exception as e:
            report = _once(data, f"wutt: {_problem(e)}\nSo wutt didn't check this change. Tell the user, and go on.")
        return agent.after_edit(data, report)
    if event == "stop":
        try:
            hold, tell = _stop(data, ask)
        except Exception as e:
            hold, tell = "", f"wutt couldn't check the docs: {_problem(e)}"
        return agent.at_stop(data, hold, tell)
    print(f"wutt: unknown hook event '{event}'", file=sys.stderr)
    return 1


def _input(stdin: str) -> dict:
    try:
        data = json.loads(stdin or "{}")
    except json.JSONDecodeError:
        return {}
    return data if isinstance(data, dict) else {}


def _problem(e: Exception) -> str:
    """Why there was no check. An error that nobody foresaw is wutt's own (ADR 0026)."""
    return str(e) if isinstance(e, CheckError) else f"wutt itself failed: {type(e).__name__}: {e}"


def _once(data: dict, text: str) -> str:
    """A text that a session needs to hear only once, or nothing if it has."""
    config, session = find_config(_cwd(data)), data.get("session_id")
    if config is None or not session:
        return text
    try:
        if recall(config.parent, "failed", session) == text:
            return ""
        remember(config.parent, "failed", session, text, SESSIONS)
    except OSError:   # perhaps this is what failed in the first place
        pass
    return text


# -- Claude Code --------------------------------------------------------------------------


def claude(event: str, stdin: str, ask: bool = True) -> int:
    return _run(event, _input(stdin), Agent(FOLDERS["claude"], _edited_file, _block, _block_or_tell), ask)


def _edited_file(data: dict) -> list[str]:
    path = (data.get("tool_input") or {}).get("file_path")
    return [str(path)] if path else []


def _block(data: dict, report: str) -> int:
    if not report:
        return 0
    print(report, file=sys.stderr)
    return 2


def _block_or_tell(data: dict, hold: str, tell: str) -> int:
    if tell and not hold:
        print(json.dumps({"systemMessage": tell}))
    return _block(data, hold)


# -- Codex --------------------------------------------------------------------------------


def codex(event: str, stdin: str, ask: bool = True) -> int:
    return _run(event, _input(stdin), Agent(FOLDERS["codex"], _patched_files, _add_context, _block_or_tell), ask)


def _patched_files(data: dict) -> list[str]:
    """Codex edits files with `apply_patch`, and the hook gets the patch. One patch may change several files."""
    if data.get("tool_name") != "apply_patch":
        return []
    return [path.strip() for path in PATCHED.findall(str((data.get("tool_input") or {}).get("command") or ""))]


def _add_context(data: dict, report: str) -> int:
    """Exit code 2 would make Codex replace the result of the edit with the report, as if the edit had failed."""
    if report:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": report}}))
    return 0


# -- Antigravity --------------------------------------------------------------------------


def antigravity(event: str, stdin: str, ask: bool = True) -> int:
    data = _input(stdin)
    call = data.get("toolCall") or {}
    args = call.get("args") or {}
    shell = call.get("name") == "run_command"
    # A subagent has its own conversation, and the one it works for answers for its edits.
    session = data.get("rootConversationId") or data.get("conversationId")
    data |= {"cwd": data.get("cwd") or next(iter(data.get("workspacePaths") or []), None), "session_id": session,
             "tool_name": SHELLS[0] if shell else call.get("name"), "tool_use_id": call.get("id"),
             "tool_input": {"command": args.get("CommandLine")} if shell else args,
             "stop_hook_active": data.get("continuationActive")}
    if event == "pre-shell":
        print("{}")   # no decision, so Antigravity asks for permission as it would without wutt
    if event == "stop" and (data.get("terminationReason", FINISHED[0]) not in FINISHED
                            or data.get("conversationId") != session):
        return _continue(data, "", "")   # the user or a limit stopped the agent, or this is a subagent
    return _run(event, data, Agent(FOLDERS["antigravity"], _written_file, _add_to_result, _continue), ask)


def _written_file(data: dict) -> list[str]:
    path = data["tool_input"].get("Path")
    return [str(path)] if path and not data.get("error") else []


def _add_to_result(data: dict, report: str) -> int:
    """After a tool call, a hook can't say anything to the agent, but it can replace the tool's result."""
    result = str(data.get("result") or "").rstrip()
    print(json.dumps({"overwriteResult": f"{result}\n\n{report}".lstrip()} if report else {}))
    return 0


def _continue(data: dict, hold: str, tell: str) -> int:
    """Nothing a hook says at the end reaches the user, so the agent has to pass it on, which takes one more round."""
    config = find_config(_cwd(data))
    if tell and not hold and config is not None:
        told = recall(config.parent, "told", data["session_id"]) if data["stop_hook_active"] else None
        if told != tell:
            remember(config.parent, "told", str(data["session_id"]), tell, SESSIONS)
            hold = ("wutt: you can stop now, but the user can't see the following message from wutt. End with a short "
                    f"message that passes it on, and say why the problem remains.\n{tell}")
    print(json.dumps({"decision": "continue", "reason": hold} if hold else {"decision": ""}))
    return 0


# -- what all of them share ---------------------------------------------------------------


def _cwd(data: dict) -> Path:
    return Path(data.get("cwd") or Path.cwd()).resolve()


def _check(config: Path) -> list[Diagnostic]:
    facts = load(config)
    return run(facts, Settings(facts.config, facts.config_path, facts.config_lines)).diagnostics


# -- after an edit --------------------------------------------------------------------


def _post_edit(data: dict, agent: Agent) -> str:
    """What the agent should hear after a tool call."""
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
    return _skill_hint(data, next(iter(edited)).parent, agent) + text if text else ""


def _check_edit(data: dict, config: Path, paths: list[Path], since: float) -> str:
    """What an agent should hear after it changed these files of one project."""
    root = config.parent
    docs: list[Path] = []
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
    except CheckError as e:
        if docs or any(p == config or p.suffix.lower() in (*MARKDOWN, *HTML) for p in paths):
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


def _pre_shell(data: dict) -> None:
    """Note when a command starts, for an agent that doesn't say afterwards how long it ran."""
    config = find_config(_cwd(data))
    if config is not None and data.get("tool_use_id"):
        remember(config.parent, "commands", data["tool_use_id"], watch.now(), COMMANDS)


def _started(data: dict) -> float:
    """When the shell command started that has just ended."""
    config = find_config(_cwd(data))
    noted = recall(config.parent, "commands", data.get("tool_use_id")) if config else None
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
            or recall(root, "hinted", session)):
        return ""
    remember(root, "hinted", session, True, SESSIONS)
    return ("wutt: the wutt skill explains these conventions and lists this project's terms; load it before "
            "writing more.\n")


# -- before the agent stops -------------------------------------------------------------


def _checked(home: Path, session: str | None) -> dict[str, float]:
    """The projects whose docs this session edited, and when wutt last checked each because of that."""
    return recall(home, "sessions", session) or {}


def _remember(data: dict, root: Path) -> None:
    """Note, in the project the session runs in, that this session edited the docs under `root`."""
    session = data.get("session_id")
    if not session:
        return
    home = find_config(_cwd(data))
    home = home.parent if home else root
    remember(home, "sessions", session, {**_checked(home, session), str(root): watch.now()}, SESSIONS)


def _stop(data: dict, ask: bool) -> tuple[str, str]:
    """Why the agent can't stop yet, and what the user should hear if it can. Both may be empty."""
    config = find_config(_cwd(data))
    if config is None:
        return "", ""
    home, session = config.parent, data.get("session_id")
    # Without a session ID, wutt can't tell who edited what, so it checks the project.
    roots = _checked(home, session) if session else [str(home)]
    reports, told = [], []
    for root in map(Path, roots):
        if not (root / CONFIG_NAME).is_file():
            continue   # a worktree that is gone
        try:
            errors = [d for d in _check(root / CONFIG_NAME) if d.level == ERROR]
        except Exception as e:   # the agent can't always repair this, so it isn't held
            told.append(f"wutt couldn't check the docs: {_problem(e)}")
            continue
        fingerprints = sorted(d.fingerprint for d in errors)
        previous = recall(root, "held", session or "")
        remember(root, "held", session or "", fingerprints, SESSIONS)
        if not errors:
            question = review.ask(root, session, bool(data.get("stop_hook_active"))) if ask and session else ""
            if question:
                reports.append(question)
            continue
        if data.get("stop_hook_active") and previous == fingerprints:
            told.append(f"wutt let the agent stop although {plural(len(errors), 'error')} "
                        f"{'remains' if len(errors) == 1 else 'remain'}, because its last attempt changed none of "
                        f"them:\n{format_agent(errors)}")
            continue
        reports.append(f"wutt: the docs have {plural(len(errors), 'error')} from rules this project made mandatory. "
                       "Fix them before finishing. If a rule can't be satisfied without making the docs worse, stop "
                       f"and say why instead of working around it.\n{format_agent(errors)}")
    return "\n".join(reports), "\n".join(told)
