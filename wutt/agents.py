"""What differs from one agent to the next: how to read and answer its hooks, and how to install them.

What to say is the same for all of them, and `hooks.py` decides it (ADR 0039). To support another agent, add a class
here. `wutt hook` and `wutt init` then know it.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import sys
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from .config import ConfigError, find_config
from .files import recall, remember

MAX_SESSIONS = 20   # how many sessions to remember
PATCHED = re.compile(r"^[ \t]*\*\*\* (?:(?:Add|Update|Delete) File|Move to): (.+)$", re.MULTILINE)
FINISHED = ("NO_TOOL_CALL", "TERMINAL_STEP_TYPE")   # why Antigravity stops if the agent itself is done


@dataclass(frozen=True)
class HookCall:
    """What an agent tells a hook, in the same words for every agent."""
    cwd: Path                                         # where the session runs
    session: str | None = None
    edited: list[str] = field(default_factory=list)   # the files that a tool changed, as the agent names them
    command: str | None = None                        # the shell command, if the tool was a shell
    command_id: str | None = None                     # the same before and after a command
    seconds: float | None = None                      # how long the command ran
    result: str = ""                                  # what the tool returned
    held_before: bool = False                         # the agent goes on only because a stop hook held it
    may_hold: bool = True                             # whether a stop hook may hold it at all


@dataclass(frozen=True)
class HookEntry:
    event: str                  # the agent's name for the event
    wutt_event: str             # wutt's name for it
    matcher: str | None = None  # the tools it is for


class Agent:
    name: str
    skills: str                      # the folder with its skills, from the project
    settings_file: str               # where its hooks are set up, from the project
    hooks: tuple[HookEntry, ...]
    after_install: str               # what else the user should know once the hooks are there

    # -- a hook runs ----------------------------------------------------------------------

    def read_basics(self, data: dict) -> HookCall:
        """What wutt needs for any answer. This works for every input, also if the agent has changed its form."""
        raise NotImplementedError

    def read(self, data: dict) -> HookCall:
        """All of the input. Fails if it has a form that wutt doesn't know."""
        raise NotImplementedError

    def before_command(self) -> int:
        """Let a command start. Returns the exit code, as the other two do."""
        return 0

    def after_edit(self, call: HookCall, report: str) -> int:
        """Tell the agent this report, which may be empty."""
        raise NotImplementedError

    def at_stop(self, call: HookCall, hold: str, tell: str) -> int:
        """Hold the agent for this reason, or let it stop and tell the user this. Both may be empty."""
        raise NotImplementedError

    # -- setting up the hooks -------------------------------------------------------------

    def hook_command(self, root: Path, wutt: str) -> str:
        """How a hook runs wutt. It may start in any folder of the project.

        `wutt` is how to write it in a shell, and may be a path from the project's root.
        """
        return self.from_project(root, wutt) if "/" in wutt and not wutt.startswith(("/", "~")) else wutt

    def from_project(self, root: Path, path: str) -> str:
        raise NotImplementedError

    def hooks_by_event(self, settings: dict) -> dict:
        """The part of the agent's settings that lists hooks by event."""
        return part(settings, "hooks", dict)

    def runs_wutt(self, command: str, event: str = "") -> bool:
        """Whether a command is wutt's hook for this agent, wherever wutt is. On Windows, its name ends in .exe."""
        event = f" --event {event}" if event else ""
        return re.search(rf"\bwutt(?:\.exe)?\W* hook {self.name}{event}\b", command, re.IGNORECASE) is not None

    def settings_entry(self, matcher: str | None, hook: dict) -> dict:
        return {"matcher": matcher, "hooks": [hook]} if matcher else {"hooks": [hook]}

    def allow_skill(self, settings: dict) -> None:
        """Let the agent load the skill without asking the user, if it would ask."""


class _ExitCodeAgent(Agent):
    """Claude Code and Codex: exit code 2 sends stderr to the agent, and with exit code 0 nobody sees stderr.

    So a message for the user goes to stdout as JSON, in `systemMessage`.
    """
    shells = ("Bash", "PowerShell")

    def read_basics(self, data: dict) -> HookCall:
        return HookCall(cwd=_folder(data.get("cwd")), session=_id(data.get("session_id")),
                        held_before=bool(data.get("stop_hook_active")))

    def read(self, data: dict) -> HookCall:
        tool = data.get("tool_input") or {}
        took = data.get("duration_ms")
        return replace(self.read_basics(data), edited=self.edited(data, tool),
                       command=str(tool.get("command") or "") if data.get("tool_name") in self.shells else None,
                       command_id=_id(data.get("tool_use_id")),
                       seconds=took / 1000 if isinstance(took, int | float) else None)

    def edited(self, data: dict, tool: dict) -> list[str]:
        raise NotImplementedError

    def after_edit(self, call: HookCall, report: str) -> int:
        return self._send(report)

    def at_stop(self, call: HookCall, hold: str, tell: str) -> int:
        if tell and not hold:
            print(json.dumps({"systemMessage": tell}))
        return self._send(hold)

    def _send(self, text: str) -> int:
        if not text:
            return 0
        print(text, file=sys.stderr)
        return 2


class Claude(_ExitCodeAgent):
    name = "claude"
    skills = ".claude/skills"
    settings_file = ".claude/settings.json"
    hooks = (HookEntry("PostToolUse", "post-edit", "Edit|Write|Bash|PowerShell"),
             HookEntry("PostToolUseFailure", "post-edit", "Bash|PowerShell"),   # it may still have changed a page
             HookEntry("Stop", "stop"))
    after_install = ", and allowed the agent to load the skill."

    def edited(self, data: dict, tool: dict) -> list[str]:
        path = tool.get("file_path")
        return [str(path)] if path else []

    def from_project(self, root: Path, path: str) -> str:
        return f'"$CLAUDE_PROJECT_DIR"/{path}'

    def allow_skill(self, settings: dict) -> None:
        # The skill pre-approves read-only wutt commands, so Claude Code asks before the agent loads it.
        allowed = part(part(settings, "permissions", dict), "allow", list)
        if "Skill(wutt)" not in allowed:
            allowed.append("Skill(wutt)")


class Codex(_ExitCodeAgent):
    name = "codex"
    skills = ".agents/skills"
    settings_file = ".codex/hooks.json"
    hooks = (HookEntry("PreToolUse", "pre-shell", "Bash"),   # it doesn't say afterwards how long a command ran
             HookEntry("PostToolUse", "post-edit", "apply_patch|Bash"),
             HookEntry("Stop", "stop"))
    after_install = ". Codex runs them after you trust the project and approve them with /hooks in Codex."

    def edited(self, data: dict, tool: dict) -> list[str]:
        """Codex edits files with `apply_patch`, and the hook gets the patch. One patch may change several files."""
        if data.get("tool_name") != "apply_patch":
            return []
        return [path.strip() for path in PATCHED.findall(str(tool.get("command") or ""))]

    def after_edit(self, call: HookCall, report: str) -> int:
        """Exit code 2 would make Codex replace the result of the edit with the report, as if the edit had failed."""
        if report:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": report}}))
        return 0

    def from_project(self, root: Path, path: str) -> str:
        top = next((d for d in [root, *root.parents] if (d / ".git").exists()), None)
        if top is None or os.name == "nt":   # without Git, Codex reads the hooks only when it starts in this folder
            return path
        folders = [shlex.quote(name) for name in root.relative_to(top).parts]   # whoever chose the names
        return "/".join(['"$(git rev-parse --show-toplevel)"', *folders, path])


class Antigravity(Agent):
    """It reads only JSON on stdout and ignores exit codes. One key that it doesn't know makes the whole answer invalid.

    Nothing a hook says at the end reaches the user.
    """
    name = "antigravity"
    skills = ".agents/skills"
    settings_file = ".agents/hooks.json"
    hooks = (HookEntry("PreToolUse", "pre-shell", "run_command"),   # nor does it say how long a command ran
             HookEntry("PostToolUse", "post-edit", "write_file|edit_file|run_command"),
             HookEntry("Stop", "stop"))
    after_install = ". Antigravity runs them once you trust the project's folder."

    def read_basics(self, data: dict) -> HookCall:
        # A subagent has its own conversation, and the one it works for answers for its edits.
        session = data.get("rootConversationId") or data.get("conversationId")
        is_subagent = data.get("conversationId") != session
        workspaces = data.get("workspacePaths")
        first = workspaces[0] if isinstance(workspaces, list) and workspaces else None
        return HookCall(cwd=_folder(data.get("cwd") or first), session=_id(session),
                        result=str(data.get("result") or ""), held_before=bool(data.get("continuationActive")),
                        may_hold=not is_subagent and data.get("terminationReason", FINISHED[0]) in FINISHED)

    def read(self, data: dict) -> HookCall:
        tool = data.get("toolCall") or {}
        args = tool.get("args") or {}
        path = args.get("Path") if not data.get("error") else None
        return replace(self.read_basics(data), edited=[str(path)] if path else [],
                       command=str(args.get("CommandLine") or "") if tool.get("name") == "run_command" else None,
                       command_id=_id(tool.get("id")))

    def before_command(self) -> int:
        print("{}")   # no decision, so Antigravity asks for permission as it would without wutt
        return 0

    def after_edit(self, call: HookCall, report: str) -> int:
        """After a tool call, a hook can't say anything to the agent, but it can replace the tool's result."""
        result = f"{call.result.rstrip()}\n\n{report}".lstrip()
        print(json.dumps({"overwriteResult": result} if report else {}))
        return 0

    def at_stop(self, call: HookCall, hold: str, tell: str) -> int:
        """The agent has to pass on what the user should hear, which takes one more round."""
        config = find_config(call.cwd)
        if tell and not hold and config is not None:
            session = str(call.session or "unknown")   # conversations without an ID share one, so each one can end
            told = recall(config.parent, "told", session, str) if call.held_before else None
            noted = remember(config.parent, "told", session, tell, MAX_SESSIONS)
            if told != tell and (noted or not call.held_before):   # else nothing would end this
                hold = ("wutt: you can stop now, but the user can't see the following message from wutt. End with a "
                        f"short message that passes it on, and say why the problem remains.\n{tell}")
        print(json.dumps({"decision": "continue", "reason": hold} if hold else {"decision": ""}))
        return 0

    def from_project(self, root: Path, path: str) -> str:
        # It runs a hook in the folder of its hooks.json. On Windows, a quote after `\` would count as escaped.
        path = f'"../{path[1:]}' if path.startswith('"') else f"../{path}"
        return path.replace("/", "\\") if os.name == "nt" else path

    def hooks_by_event(self, settings: dict) -> dict:
        # Here, every group of hooks has a name, which the user may have changed.
        ours = [g for g in settings.values() if isinstance(g, dict) and self.runs_wutt(json.dumps(g))]
        return ours[0] if ours else part(settings, "wutt", dict)

    def settings_entry(self, matcher: str | None, hook: dict) -> dict:
        return super().settings_entry(matcher, hook) if matcher else hook


def part(settings: dict, key: str, kind: type[dict] | type[list]) -> Any:
    """An object or a list in an agent's settings, which is new and empty if there is none."""
    found = settings.setdefault(key, kind())
    if not isinstance(found, kind):
        raise ConfigError(f"`{key}` isn't {'an object' if kind is dict else 'a list'}")
    return found


def _folder(path: Any) -> Path:
    """The folder that the agent names, or else the one it started the hook in."""
    return Path(path if path and isinstance(path, str) else Path.cwd()).resolve()


def _id(value: Any) -> str | None:
    return str(value) if value and isinstance(value, str | int) else None


CLAUDE, CODEX, ANTIGRAVITY = Claude(), Codex(), Antigravity()
AGENTS: dict[str, Agent] = {agent.name: agent for agent in (CLAUDE, CODEX, ANTIGRAVITY)}
