from __future__ import annotations

import os
from pathlib import Path

import pytest

from songshare_analysis.essentia import vocals


@pytest.mark.essentia
def test_extract_vocals_basic():
    pytest.importorskip("essentia.standard")

    base = os.path.normpath(
        os.path.join(os.path.dirname(__file__), "..", "..", "test_data")
    )
    candidate = os.path.join(base, "essentia_fixture.mp3")

    d = vocals.extract_vocals(Path(candidate))
    assert isinstance(d, dict)
    assert "vocals" in d
    assert isinstance(d["vocals"], dict)
