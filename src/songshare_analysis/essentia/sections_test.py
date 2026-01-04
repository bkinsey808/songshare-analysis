from __future__ import annotations

import os
from pathlib import Path

import pytest

from songshare_analysis.essentia import sections


@pytest.mark.essentia
def test_extract_sections_basic():
    pytest.importorskip("essentia.standard")

    base = os.path.normpath(
        os.path.join(os.path.dirname(__file__), "..", "..", "test_data")
    )
    candidate = os.path.join(base, "essentia_fixture.mp3")

    d = sections.extract_sections(Path(candidate))
    assert isinstance(d, dict)
    assert isinstance(d.get("sections"), list)
    assert all("start" in s and "end" in s for s in d.get("sections", []))
