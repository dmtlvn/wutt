"""Everything CI checks, in parallel: ruff, pyright, wutt on its own docs, the docs site, the release notes, the tests.

Prints only what failed.
"""

from __future__ import annotations

import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PYTEST = ["pytest", "-q", "-p", "no:cacheprovider"]
RULES = ["tests/test_scenarios.py", "tests/test_rule_output.py", "tests/test_rule_examples.py"]
PROPERTIES = ["tests/test_property.py"]
STEPS = {
    "lint": ["ruff", "check", "wutt", "tests", "tools", ".claude/hooks"],
    "types": ["pyright", "--pythonpath", sys.executable],
    "docs": ["wutt", "check"],
    "docs site": ["mkdocs", "build", "--strict"],   # not with -q, which would also hide the warnings from --strict
    "release notes": ["tools.release"],
    "tests: rules": [*PYTEST, *RULES],
    "tests: properties": [*PYTEST, *PROPERTIES],
    "tests: the rest": [*PYTEST, "tests", *(f"--ignore={p}" for p in RULES + PROPERTIES)],
}


def run(step: str) -> tuple[str, int, float, str]:
    start = time.perf_counter()
    done = subprocess.run([sys.executable, "-m", *STEPS[step]], cwd=ROOT, capture_output=True, text=True,
                          errors="replace", check=False)   # on Windows, not every step prints in the same encoding
    return step, done.returncode, time.perf_counter() - start, (done.stdout + done.stderr).strip()


def main() -> int:
    failed = 0
    with ThreadPoolExecutor(len(STEPS)) as pool:
        for step, code, seconds, output in pool.map(run, STEPS):
            print(f"{'FAIL' if code else 'ok':4} {step} ({seconds:.1f} s)")
            if code:
                failed += 1
                print("\n".join(output.splitlines()[-60:]), end="\n\n")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
