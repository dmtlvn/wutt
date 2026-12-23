"""The expected numbers are what wordfreq 3.1.1 answers, unless a comment says otherwise."""

import pytest

from wutt.frequency import zipf


@pytest.mark.parametrize("word, expected", [
    ("the", 7.73), ("bank", 5.16), ("Bank", 5.16), ("tiler", 1.91), ("zzzqx", 0.0), ("won't", 5.34), ("won’t", 5.34),
    ("naïve", 3.07), ("DMA-queue", 2.71),                    # one rare part makes the whole rare
    ("7", 5.55), ("404", 3.24), ("8086", 1.33), ("fp16", 0.12),
    ("2024", 4.63),                                          # 4.71 there; years are a rough estimate here
    ("", 0.0), ("--", 0.0),
])
def test_zipf(word, expected):
    assert zipf(word) == pytest.approx(expected, abs=0.011)
