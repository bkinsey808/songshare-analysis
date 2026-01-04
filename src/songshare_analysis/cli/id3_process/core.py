from __future__ import annotations

from logging import Logger
from pathlib import Path

from songshare_analysis.cli.id3_cli_print import (
    _fetch_and_print_musicbrainz,
    _print_basic_info,
    _should_skip_mb_fetch,
)
from songshare_analysis.id3.io import read_id3

from .analysis import ProcessArgs, _apply_analysis_tags, _maybe_run_analysis
from .iter import _iter_audio_files


def _process_file(
    f: Path,
    args: ProcessArgs,
    logger: Logger,
) -> dict[str, bool | None]:
    try:
        info = read_id3(f)
    except Exception:  # pragma: no cover - simple error path
        logger.exception("Failed to read tags from %s", str(f))
        return {"applied": False, "embed": None}

    tags = _print_basic_info(info, logger, getattr(args, "verbose", False))

    if not (
        getattr(args, "fetch_metadata", False)
        or getattr(args, "fetch-metadata", False)
        or getattr(args, "analyze", False)
        or getattr(args, "apply_tags", False)
    ):
        return {"applied": False, "embed": None}

    timing = _maybe_run_analysis(f, args, logger, tags)

    if getattr(args, "apply_tags", False):
        res = _apply_analysis_tags(f, args, logger, tags)
        if timing is not None:
            res["rhythm_timing"] = timing
        return res

    if tags.get("TXXX:musicbrainz_recording_id") or tags.get(
        "TXXX:musicbrainz_release_id"
    ):
        return {"applied": False, "embed": None, "skipped": True}

    if getattr(args, "mb_fetch_missing", False) and _should_skip_mb_fetch(tags):
        if getattr(args, "verbose", False):
            logger.info("Skipping MusicBrainz lookup (tags present)")
        return {"applied": False, "embed": None}

    mb_info = _fetch_and_print_musicbrainz(
        tags, logger, getattr(args, "verbose", False)
    )
    if not mb_info:
        return {"applied": False, "embed": None}

    from songshare_analysis.cli.id3_cli_apply import _maybe_propose_and_apply

    return _maybe_propose_and_apply(f, args, logger, mb_info, tags)


def _file_result_to_counters(res: dict) -> dict:
    c = {
        "tags_applied": 1 if res.get("applied") else 0,
        "covers_embedded": 1 if res.get("embed") is True else 0,
        "covers_failed": 1 if res.get("embed") is False else 0,
        "files_skipped": 1 if res.get("skipped") else 0,
        "covers_already_present": 1 if res.get("cover_already_present") else 0,
        "covers_download_attempted": (1 if res.get("cover_download_attempted") else 0),
        "covers_download_success": 1 if res.get("cover_download_success") else 0,
        "tit2_changed": 1 if res.get("tit2_changed") else 0,
        "rhythm_detected": 0,
        "rhythm_human": 0,
        "rhythm_clicktrack": 0,
        "rhythm_uncertain": 0,
        "beat_cv_sum": 0.0,
        "beat_cv_count": 0,
    }
    timing = res.get("rhythm_timing")
    if isinstance(timing, dict):
        c["rhythm_detected"] = 1
        label = timing.get("label")
        if label == "human":
            c["rhythm_human"] = 1
        elif label == "clicktrack":
            c["rhythm_clicktrack"] = 1
        else:
            c["rhythm_uncertain"] = 1
        beat_cv = timing.get("beat_cv")
        try:
            if beat_cv is not None:
                c["beat_cv_sum"] = float(beat_cv)
                c["beat_cv_count"] = 1
        except Exception:
            pass
    return c


def _safe_read_sidecar(path: Path):
    try:
        from songshare_analysis.essentia import essentia_extractor

        return essentia_extractor.read_sidecar(path)
    except Exception:
        return None


def _print_file_summary(
    path: Path,
    res: dict,
    sidecar_changed: bool,
    non_verbose: bool,
) -> None:
    if not non_verbose:
        return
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
    pre_sidecar = _safe_read_sidecar(path)
    res = _process_file(path, args, logger)
    post_sidecar = _safe_read_sidecar(path)
    sidecar_changed = pre_sidecar != post_sidecar
    _print_file_summary(path, res, sidecar_changed, non_verbose)
    return _file_result_to_counters(res)


def _process_files_and_aggregate(
    files: list[Path],
    args: ProcessArgs,
    logger: Logger,
) -> dict:
    counters = {
        "files_processed": 0,
        "tags_applied": 0,
        "covers_embedded": 0,
        "covers_failed": 0,
        "files_skipped": 0,
        "covers_already_present": 0,
        "covers_download_attempted": 0,
        "covers_download_success": 0,
        "tit2_changed": 0,
        "rhythm_detected": 0,
        "rhythm_human": 0,
        "rhythm_clicktrack": 0,
        "rhythm_uncertain": 0,
        "beat_cv_sum": 0.0,
        "beat_cv_count": 0,
    }

    non_verbose = not getattr(args, "verbose", False)

    for f in files:
        counters["files_processed"] += 1
        inc = _process_single_file(f, args, logger, non_verbose)
        for k, v in inc.items():
            counters[k] += v

    return counters


def _process_all_files(
    files: list[Path],
    args: ProcessArgs,
    logger: Logger,
) -> tuple[
    int, int, int, int, int, int, int, int, int, int, int, int, int, float | None
]:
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


def handle_id3_command(args: ProcessArgs, logger: Logger) -> None:
    """Handle the `id3` subcommand using the provided parsed args.

    Supports operating on a single file or a directory (with optional
    recursive scanning).
    """
    p = Path(args.path)
    try:
        files = _iter_audio_files(p, getattr(args, "recursive", False))
    except Exception:  # pragma: no cover - simple error path
        logger.exception("Invalid path %s", args.path)
        return

    if not files:
        logger.info("No audio files found at %s", args.path)
        return

    (
        files_processed,
        tags_applied,
        covers_embedded,
        covers_failed,
        files_skipped,
        covers_already_present,
        covers_download_attempted,
        covers_download_success,
        tit2_changed,
        rhythm_detected,
        rhythm_human,
        rhythm_clicktrack,
        rhythm_uncertain,
        avg_beat_cv,
    ) = _process_all_files(files, args, logger)

    logger.info(
        "Processed %d files: tags applied=%d, files skipped=%d, \n"
        "covers embedded=%d, covers failed=%d, covers already present=%d, \n"
        "cover downloads attempted=%d, cover downloads successful=%d, \n"
        "TIT2 changed=%d",
        files_processed,
        tags_applied,
        files_skipped,
        covers_embedded,
        covers_failed,
        covers_already_present,
        covers_download_attempted,
        covers_download_success,
        tit2_changed,
    )

    summary_str = (
        f"Processed files: {files_processed}\n"
        f"Files skipped: {files_skipped}\n"
        f"Tags applied: {tags_applied}\n"
        f"Covers embedded: {covers_embedded}\n"
        f"Covers failed: {covers_failed}\n"
        f"Covers already present: {covers_already_present}\n"
        f"Cover downloads attempted: {covers_download_attempted}\n"
        f"Cover downloads successful: {covers_download_success}\n"
        f"TIT2 changed: {tit2_changed}\n"
        f"Rhythm detections: {rhythm_detected} (human={rhythm_human}, "
        f"clicktrack={rhythm_clicktrack}, uncertain={rhythm_uncertain})\n"
        + (f"Average beat_cv: {avg_beat_cv:.6f}\n" if avg_beat_cv is not None else "")
    )
    print(summary_str)  # noqa: T201
