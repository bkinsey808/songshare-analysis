import json
from pathlib import Path

from songshare_analysis.essentia.sidecar import read_sidecar, write_analysis_sidecar


def test_write_and_read_sidecar(tmp_path: Path):
    a = tmp_path / "a.mp3"
    a.write_text("")

    analysis = {"analysis": {"foo": "bar"}}
    sidecar = write_analysis_sidecar(a, analysis)
    assert sidecar.exists()

    data = read_sidecar(a)
    assert data == analysis


def test_read_corrupt_sidecar(tmp_path: Path, caplog):
    a = tmp_path / "a.mp3"
    a.write_text("")
    sidecar = a.with_suffix(a.suffix + ".analysis.json")
    sidecar.write_text("not-json")

    caplog.set_level("ERROR")
    res = read_sidecar(a)
    assert res is None
    assert any(
        "Failed to read analysis sidecar" in r.getMessage() for r in caplog.records
    )
