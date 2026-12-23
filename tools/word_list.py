"""Write wutt's list of English words, `wutt/data/english.txt.gz`, from the data of wordfreq.

The data of wordfreq is final, so this ran once. To run it again: `pip install wordfreq==3.1.1`, then
`python -m tools.word_list`.
"""

from __future__ import annotations

import gzip
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "wutt" / "data" / "english.txt.gz"


def main() -> None:
    from wordfreq import get_frequency_list  # pyright: ignore[reportMissingImports]
    bands = get_frequency_list("en", "large")   # band n: the words that make up 10^(-n/100) of all text
    text = "".join(f" {' '.join(words)} \n" if words else "\n" for words in bands)
    OUT.write_bytes(gzip.compress(text.encode("utf-8"), 9, mtime=0))
    print(f"Wrote {sum(map(len, bands))} words to {OUT}: {OUT.stat().st_size / 1e6:.1f} MB.")


if __name__ == "__main__":
    main()
