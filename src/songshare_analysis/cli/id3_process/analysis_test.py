from pathlib import Path
from typing import Any

import pytest

from songshare_analysis.cli.__main__ import main


def _fake_read_id3(path: Path) -> dict[str, Any]:
    return {
        "path": str(path),
        "tags": {"TIT2": "SongTitle", "TPE1": "ArtistName"},
        "info": {"length": 123},
    }


def _fake_musicbrainz_lookup(tags: dict[str, Any]) -> dict[str, str]:
    return {"recording_title": "Found"}


def test_analyze_includes_semantic_genre(monkeypatch: Any, tmp_path: Path) -> None:
    import songshare_analysis.cli.id3_process.analysis as id3_analysis

    written: list[dict] = []

    def fake_write_sidecar(path: Path, analysis: dict) -> Path:
        written.append(analysis)
        return path.with_suffix(path.suffix + ".analysis.json")

    monkeypatch.setattr(id3_analysis, "read_id3", _fake_read_id3)

    def fake_extract_basic(p: Path) -> dict:
        return {"analysis": {}}

    monkeypatch.setattr(
        id3_analysis.essentia_extractor, "extract_basic", fake_extract_basic
    )

    def fake_semantic(p: Path) -> dict:
        return {"semantic": {"genre": {"top": "Rock", "top_confidence": 0.83}}}

    monkeypatch.setattr(
        id3_analysis.essentia_extractor,
        "extract_semantic",
        fake_semantic,
    )
    monkeypatch.setattr(
        id3_analysis.essentia_extractor, "write_analysis_sidecar", fake_write_sidecar
    )

    main(["id3", "test_data/dummy.mp3", "--analyze"])  # should call our fakes

    assert written, "Sidecar write should have been called"
    analysis = written[0]
    assert "semantic" in analysis and "genre" in analysis["semantic"]
    assert analysis["semantic"]["genre"]["top"] == "Rock"


def test_non_verbose_prints_processing_path(
    monkeypatch: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    import songshare_analysis.cli.id3_process.analysis as id3_analysis

    monkeypatch.setattr(
        id3_analysis, "_iter_audio_files", lambda p, r: [Path("test_data/dummy.mp3")]
    )
    monkeypatch.setattr(id3_analysis, "read_id3", _fake_read_id3)

    def fake_extract_basic(p: Path) -> dict:
        return {"analysis": {}}

    monkeypatch.setattr(
        id3_analysis.essentia_extractor, "extract_basic", fake_extract_basic
    )

    monkeypatch.setattr(
        id3_analysis.essentia_extractor,
        "write_analysis_sidecar",
        lambda p, a: p.with_suffix(p.suffix + ".analysis.json"),
    )

    main(["id3", "test_data/dummy.mp3", "--analyze"])  # no --verbose
    out = capsys.readouterr().out
    assert "Processing: test_data/dummy.mp3" in out


def test_verbose_prints_proposed_tags_on_analyze(
    monkeypatch: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    import songshare_analysis.cli.id3_process.analysis as id3_analysis

    monkeypatch.setattr(id3_analysis, "read_id3", _fake_read_id3)

    def fake_extract_basic(p: Path) -> dict:
        return {"analysis": {}}

    monkeypatch.setattr(
        id3_analysis.essentia_extractor, "extract_basic", fake_extract_basic
    )

    def fake_semantic(p: Path) -> dict:
        return {"semantic": {"genre": {"top": "Funk", "top_confidence": 0.95}}}

    monkeypatch.setattr(
        id3_analysis.essentia_extractor,
        "extract_semantic",
        fake_semantic,
    )

    def fake_write_sidecar(path: Path, analysis: dict) -> Path:
        return path.with_suffix(path.suffix + ".analysis.json")

    monkeypatch.setattr(
        id3_analysis.essentia_extractor,
        "write_analysis_sidecar",
        fake_write_sidecar,
    )

    main(["id3", "test_data/dummy.mp3", "--analyze", "--verbose"])
    out = capsys.readouterr().out

    assert "Proposed metadata:" in out
    assert "TXXX:provenance" in out or "TXXX:genre_top" in out


def test_summary_includes_rhythm_stats(
    monkeypatch: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    import songshare_analysis.cli.id3_process.analysis as id3_analysis

    monkeypatch.setattr(id3_analysis, "read_id3", _fake_read_id3)

    def fake_extract_basic(p: Path) -> dict:
        return {
            "analysis": {"rhythm": {"beats": [i * 0.5 for i in range(8)], "bpm": 120.0}}
        }

    monkeypatch.setattr(
        id3_analysis.essentia_extractor,
        "extract_basic",
        fake_extract_basic,
    )

    monkeypatch.setattr(
        id3_analysis.essentia_extractor,
        "write_analysis_sidecar",
        lambda p, a: p.with_suffix(p.suffix + ".analysis.json"),
    )

    main(["id3", "test_data/dummy.mp3", "--analyze"])
    out = capsys.readouterr().out

    assert "Rhythm detections:" in out
    assert "human=" in out and "clicktrack=" in out


def test_skip_rhythm_when_tags_present(monkeypatch: Any) -> None:
    import songshare_analysis.cli.id3_process.analysis as id3_analysis

    def fake_read_id3(path: Path) -> dict:
        return {"path": str(path), "tags": {"TXXX:rhythm_timing": "human"}, "info": {}}

    monkeypatch.setattr(id3_analysis, "read_id3", fake_read_id3)

    def fake_extract_basic(p: Path) -> dict:
        return {
            "analysis": {"rhythm": {"beats": [i * 0.5 for i in range(8)], "bpm": 120.0}}
        }

    monkeypatch.setattr(
        id3_analysis.essentia_extractor,
        "extract_basic",
        fake_extract_basic,
    )

    def should_not_be_called(beats):
        raise AssertionError("Rhythm detector was called despite existing tags")

    import songshare_analysis.essentia.rhythm as rhythm_mod

    monkeypatch.setattr(
        rhythm_mod,
        "detect_rhythm_timing_from_beats",
        should_not_be_called,
    )

    captured = {}

    def fake_write_sidecar(path: Path, analysis: dict) -> Path:
        captured["analysis"] = analysis
        return path.with_suffix(path.suffix + ".analysis.json")

    monkeypatch.setattr(
        id3_analysis.essentia_extractor,
        "write_analysis_sidecar",
        fake_write_sidecar,
    )

    main(["id3", "test_data/dummy.mp3", "--analyze"])

    assert "analysis" in captured
    rhythm_block = captured["analysis"].get("analysis", {}).get("rhythm", {})
    assert "timing" not in rhythm_block


def test_verbose_includes_rhythm_tags_on_analyze(
    monkeypatch: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    import songshare_analysis.cli.id3_process.analysis as id3_analysis

    monkeypatch.setattr(id3_analysis, "read_id3", _fake_read_id3)

    def fake_extract_basic(p: Path) -> dict:
        return {
            "analysis": {
                "rhythm": {"beats": [i * 0.5 for i in range(16)], "bpm": 120.0}
            }
        }

    monkeypatch.setattr(
        id3_analysis.essentia_extractor,
        "extract_basic",
        fake_extract_basic,
    )

    def fake_write_sidecar(path: Path, analysis: dict) -> Path:
        return path.with_suffix(path.suffix + ".analysis.json")

    monkeypatch.setattr(
        id3_analysis.essentia_extractor,
        "write_analysis_sidecar",
        fake_write_sidecar,
    )

    main(["id3", "test_data/dummy.mp3", "--analyze", "--verbose"])
    out = capsys.readouterr().out

    assert "Proposed metadata:" in out
    assert "TXXX:rhythm_timing" in out


def test_apply_tags_proposes_and_applies_rhythm(
    monkeypatch: Any, capsys: pytest.CaptureFixture[str]
) -> None:
    import songshare_analysis.cli.id3_cli_apply as id3_apply
    import songshare_analysis.cli.id3_process.analysis as id3_analysis

    monkeypatch.setattr(id3_analysis, "read_id3", _fake_read_id3)

    def fake_extract_basic(p: Path) -> dict:
        return {
            "analysis": {
                "rhythm": {"beats": [i * 0.5 for i in range(16)], "bpm": 120.0}
            }
        }

    monkeypatch.setattr(
        id3_analysis.essentia_extractor,
        "extract_basic",
        fake_extract_basic,
    )

    def fake_write_sidecar(path: Path, analysis: dict) -> Path:
        return path.with_suffix(path.suffix + ".analysis.json")

    monkeypatch.setattr(
        id3_analysis.essentia_extractor,
        "write_analysis_sidecar",
        fake_write_sidecar,
    )

    captured: dict = {}

    def fake_apply(f: Path, proposed: dict, logger: Any) -> bool:
        captured["proposed"] = proposed
        return True

    monkeypatch.setattr(id3_apply, "_apply_metadata_safe", fake_apply)

    main(["id3", "test_data/dummy.mp3", "--analyze", "--apply-tags", "--yes"])

    out = capsys.readouterr().out
    assert "TXXX:rhythm_timing" in out
    assert "proposed" in captured
    assert "TXXX:rhythm_timing" in captured["proposed"]
