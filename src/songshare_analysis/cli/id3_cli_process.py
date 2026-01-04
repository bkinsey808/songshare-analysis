"""Facade module for ID3 CLI processing helpers.

This module keeps previously-public helper names available while the
implementation is split across smaller modules in `id3_process/`.
"""

from __future__ import annotations

from logging import Logger
from pathlib import Path

from .id3_process import analysis as _analysis
from .id3_process import core as _core
from .id3_process import iter as _iter

# Map public names to the smaller submodules so callers can import the
# previously-exported symbols from this facade without any change.
ProcessArgs = _analysis.ProcessArgs
_apply_analysis_tags = _analysis._apply_analysis_tags
_maybe_run_analysis = _analysis._maybe_run_analysis
_write_basic_sidecar = _analysis._write_basic_sidecar

_file_result_to_counters = _core._file_result_to_counters
_process_file = _core._process_file
_process_files_and_aggregate = _core._process_files_and_aggregate
_process_single_file = _core._process_single_file
_process_all_files = _core._process_all_files
_safe_read_sidecar = _core._safe_read_sidecar
_print_file_summary = _core._print_file_summary
handle_id3_command = _core.handle_id3_command

_iter_audio_files = _iter._iter_audio_files

__all__ = [
    "ProcessArgs",
    "_apply_analysis_tags",
    "_maybe_run_analysis",
    "_write_basic_sidecar",
    "_file_result_to_counters",
    "_process_file",
    "_process_files_and_aggregate",
    "_process_single_file",
    "_process_all_files",
    "_safe_read_sidecar",
    "_print_file_summary",
    "_iter_audio_files",
    "handle_id3_command",
]


def _process_files_and_aggregate(
    files: list[Path], args: ProcessArgs, logger: Logger
) -> dict:
    return _core._process_files_and_aggregate(files, args, logger)


def _file_result_to_counters(res: dict) -> dict:
    return _core._file_result_to_counters(res)


def _safe_read_sidecar(path: Path):
    return _core._safe_read_sidecar(path)


def _print_file_summary(
    path: Path,
    res: dict,
    sidecar_changed: bool,
    non_verbose: bool,
) -> None:
    if not non_verbose:
        return
    # Compute cover status
    cover_status = "none"
    if res.get("cover_already_present"):
        cover_status = "already-present"
    elif res.get("embed") is True:
        cover_status = "embedded"
    elif res.get("embed") is False:
        cover_status = "embed-failed"

    tags_status = "applied" if res.get("applied") else "unchanged"
    json_status = "updated" if sidecar_changed else "unchanged"

    print(f"Processing: {path}")  # noqa: T201
    print(f"  Cover: {cover_status}")  # noqa: T201
    print(f"  Tags: {tags_status}")  # noqa: T201
    print(f"  Sidecar: {json_status}")  # noqa: T201


def _process_single_file(
    path: Path,
    args: ProcessArgs,
    logger: Logger,
    non_verbose: bool,
) -> dict:
    """Process a single file and return counter increments dict.

    This extracts the per-file branching so `_process_files_and_aggregate`
    itself stays small and easy to reason about (reduces McCabe complexity).
    """
    pre_sidecar = _safe_read_sidecar(path)
    res = _process_file(path, args, logger)
    post_sidecar = _safe_read_sidecar(path)
    sidecar_changed = pre_sidecar != post_sidecar
    _print_file_summary(path, res, sidecar_changed, non_verbose)
    return _file_result_to_counters(res)


def _process_all_files(
    files: list[Path],
    args: ProcessArgs,
    logger: Logger,
) -> tuple[
    int, int, int, int, int, int, int, int, int, int, int, int, int, float | None
]:
    """Process a list of files and return counters.

    Returns a tuple with the existing counters followed by rhythm stats:
    (processed, applied, embedded, failed, skipped, already_present,
     download_attempted, download_success, tit2_changed,
     rhythm_detected, rhythm_human, rhythm_clicktrack, rhythm_uncertain,
     avg_beat_cv_or_None)
    """
    counters = _process_files_and_aggregate(files, args, logger)

    avg_beat_cv: float | None = None
    if counters["beat_cv_count"] > 0:
        avg_beat_cv = counters["beat_cv_sum"] / counters["beat_cv_count"]

    return (
        counters["files_processed"],
        counters["tags_applied"],
        counters["covers_embedded"],
        counters["covers_failed"],
        counters["files_skipped"],
        counters["covers_already_present"],
        counters["covers_download_attempted"],
        counters["covers_download_success"],
        counters["tit2_changed"],
        counters["rhythm_detected"],
        counters["rhythm_human"],
        counters["rhythm_clicktrack"],
        counters["rhythm_uncertain"],
        avg_beat_cv,
    )


def _iter_audio_files(path: Path, recursive: bool) -> list[Path]:
    """Return a list of audio files at `path`. If `path` is a file, return it.

    When `recursive` is True and `path` is a directory, walk subdirectories
    recursively and accumulate candidate audio files by suffix.
    """
    suffixes = {".mp3", ".mp4", ".m4a", ".flac", ".wav", ".ogg"}

    # If this looks like a file, just return it (even if it doesn't exist).
    # This preserves backward compatibility with callers that pass a filename
    # which may not be present during unit tests (we rely on monkeypatched
    # read_id3 behavior in tests).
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



