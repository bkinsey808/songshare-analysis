from pathlib import Path

from songshare_analysis.cli.id3_process.iter import _iter_audio_files


def test_iter_returns_file_when_path_is_file(tmp_path: Path) -> None:
    f = tmp_path / "song.mp3"
    f.write_text("dummy")

    got = _iter_audio_files(f, recursive=False)
    assert got == [f]


def test_iter_returns_path_when_missing(tmp_path: Path) -> None:
    missing = tmp_path / "missing.mp3"
    assert not missing.exists()

    got = _iter_audio_files(missing, recursive=True)
    assert got == [missing]


def test_iter_non_recursive_returns_only_top_level(tmp_path: Path) -> None:
    d = tmp_path / "music"
    d.mkdir()
    (d / "a.mp3").write_text("a")
    sub = d / "sub"
    sub.mkdir()
    (sub / "b.mp3").write_text("b")

    got = _iter_audio_files(d, recursive=False)
    assert set(got) == {d / "a.mp3"}


def test_iter_recursive_returns_nested_files_and_is_case_insensitive(
    tmp_path: Path,
) -> None:
    d = tmp_path / "music"
    d.mkdir()
    (d / "top.MP3").write_text("t")
    (d / "ignore.txt").write_text("x")
    sub = d / "nested"
    sub.mkdir()
    (sub / "other.flac").write_text("o")
    (sub / "weird.WaV").write_text("w")

    got = _iter_audio_files(d, recursive=True)
    expected = {d / "top.MP3", sub / "other.flac", sub / "weird.WaV"}
    assert set(got) == expected
