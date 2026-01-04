from __future__ import annotations

import os
from pathlib import Path

import pytest

from songshare_analysis.essentia import tonal


@pytest.mark.essentia
def test_extract_tonal_basic():
    pytest.importorskip("essentia.standard")

    base = os.path.normpath(
        os.path.join(os.path.dirname(__file__), "..", "..", "test_data")
    )
    candidate = os.path.join(base, "essentia_fixture.mp3")

    d = tonal.extract_tonal(Path(candidate))

    assert isinstance(d, dict)
    assert "tonal" in d
    assert "chroma" in d
    assert "mfcc" in d
