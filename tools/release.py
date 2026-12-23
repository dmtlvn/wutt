"""Prints the release notes of the current version: its section in CHANGELOG.md.

    python -m tools.release           fails if the changelog has no section for the version
    python -m tools.release v1.2.3    also fails if the tag doesn't match the version
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from wutt import __version__

CHANGELOG = Path(__file__).resolve().parent.parent / "CHANGELOG.md"


def main(tag: str | None = None) -> int:
    if tag is not None and tag != f"v{__version__}":
        print(f"The tag {tag} doesn't match the version {__version__} in wutt/__init__.py.", file=sys.stderr)
        return 1
    parts = re.split(r"^## (.+)$", CHANGELOG.read_text(encoding="utf-8"), flags=re.MULTILINE)
    notes = dict(zip(parts[1::2], parts[2::2], strict=True)).get(__version__, "").strip()
    if not notes:
        print(f"CHANGELOG.md has no '## {__version__}' section, or an empty one.", file=sys.stderr)
        return 1
    print(notes)
    return 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
