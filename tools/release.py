"""Prints the release notes of the current version: its section in CHANGELOG.md.

    python -m tools.release           fails if the changelog has no section for the version
    python -m tools.release v1.2.3    also fails if the tag doesn't match the version
"""

from __future__ import annotations

import io
import re
import sys
from pathlib import Path

from wutt import __version__

ROOT = Path(__file__).resolve().parent.parent
CHANGELOG = ROOT / "CHANGELOG.md"
FILES = "https://github.com/dmtlvn/wutt/blob"
LINK = re.compile(r"(?<=\]\()(?![a-z]+:|#)([^)\s#]+)")   # the file in a relative link


def main(tag: str | None = None) -> int:
    if tag is not None and tag != f"v{__version__}":
        print(f"The tag {tag} doesn't match the version {__version__} in wutt/__init__.py.", file=sys.stderr)
        return 1
    parts = re.split(r"^## (.+)$", CHANGELOG.read_text(encoding="utf-8"), flags=re.MULTILINE)
    notes = dict(zip(parts[1::2], parts[2::2], strict=True)).get(__version__, "").strip()
    if not notes:
        print(f"CHANGELOG.md has no '## {__version__}' section, or an empty one.", file=sys.stderr)
        return 1
    if missing := [path for path in LINK.findall(notes) if not (ROOT / path).is_file()]:
        print(f"CHANGELOG.md links to files that don't exist: {', '.join(missing)}", file=sys.stderr)
        return 1
    print(LINK.sub(rf"{FILES}/v{__version__}/\1", notes))   # a relative link leads nowhere from a release page
    return 0


if __name__ == "__main__":
    if isinstance(sys.stdout, io.TextIOWrapper):
        sys.stdout.reconfigure(encoding="utf-8")   # Windows would use one that lacks characters such as `→`
    sys.exit(main(*sys.argv[1:]))
