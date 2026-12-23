"""Claude Code hooks for working on wutt itself. wutt's own hooks, for the docs, are installed next to these.

    start   remembers what the source looked like when the session began
    edit    lints an edited Python file and applies the fixes that ruff considers safe
    stop    runs tools/check.py if the source changed in this session and hasn't passed since

Exit code 2 sends the report on standard error to Claude.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
STATE = ROOT / ".claude" / "state"
SOURCES = ("wutt", "tests", "docs", "tools", ".claude/hooks", ".claude/skills")
FILES = ("pyproject.toml", "wutt.yaml")


def fingerprint() -> str:
    paths = [p for folder in SOURCES for p in (ROOT / folder).rglob("*")] + [ROOT / f for f in FILES]
    digest = hashlib.sha256()
    for path in sorted(p for p in paths if p.is_file() and "__pycache__" not in p.parts and p.name != ".DS_Store"):
        digest.update(f"{path.relative_to(ROOT)}\0".encode() + hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def session_file(call: dict) -> Path:
    name = "".join(c for c in str(call.get("session_id") or "unknown") if c.isalnum() or c in "-_")
    return STATE / f"start-{name}"


def start(call: dict) -> int:
    STATE.mkdir(parents=True, exist_ok=True)
    for old in sorted(STATE.glob("start-*"), key=lambda p: p.stat().st_mtime)[:-20]:
        old.unlink()
    path = session_file(call)
    if not path.exists():   # the event also fires when a session resumes or compacts
        path.write_text(fingerprint())
    return 0


def edit(call: dict) -> int:
    path = Path(str((call.get("tool_input") or {}).get("file_path") or ""))
    if path.suffix != ".py" or not path.is_file() or ROOT not in path.resolve().parents:
        return 0
    # F401: an import is often added one edit before its first use. The check at the end still finds unused ones.
    done = subprocess.run([sys.executable, "-m", "ruff", "check", "--fix", "--ignore", "F401", "--quiet",
                           "--output-format", "concise", str(path)],
                          cwd=ROOT, capture_output=True, text=True, check=False)
    if done.returncode == 0:
        return 0
    print(f"ruff:\n{done.stdout}{done.stderr}", file=sys.stderr)
    return 2


def stop(call: dict) -> int:
    now, passed, began = fingerprint(), STATE / "passed", session_file(call)
    if any(p.is_file() and p.read_text() == now for p in (passed, began)):
        return 0
    done = subprocess.run([sys.executable, "tools/check.py"], cwd=ROOT, capture_output=True, text=True, check=False)
    if done.returncode == 0:
        STATE.mkdir(parents=True, exist_ok=True)
        passed.write_text(now)
        return 0
    report = f"tools/check.py fails:\n{done.stdout}{done.stderr}"
    if call.get("stop_hook_active"):   # one reminder is enough; after that, the user decides
        print(json.dumps({"systemMessage": report}))
        return 0
    print(f"{report}\nFix this before finishing, or say why it can't be fixed now.", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit({"start": start, "edit": edit, "stop": stop}[sys.argv[1]](json.load(sys.stdin)))
