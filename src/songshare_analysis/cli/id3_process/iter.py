from __future__ import annotations

from pathlib import Path


def _iter_audio_files(path: Path, recursive: bool) -> list[Path]:
    """Return a list of audio files at `path`. If `path` is a file, return it.

    When `recursive` is True and `path` is a directory, walk subdirectories
    recursively and accumulate candidate audio files by suffix.
    """
    suffixes = {".mp3", ".mp4", ".m4a", ".flac", ".wav", ".ogg"}

    if path.is_file() or not path.exists():
        return [path]

    out: list[Path] = []
    if recursive:
        for dirpath, _, filenames in __import__("os").walk(str(path)):
            d = Path(dirpath)
            for fn in filenames:
                p = d / fn
                if p.suffix.lower() in suffixes:
                    out.append(p)
    else:
        for p in path.iterdir():
            if p.is_file() and p.suffix.lower() in suffixes:
                out.append(p)
    return out
