from __future__ import annotations

from logging import Logger
from pathlib import Path
from typing import Protocol

from songshare_analysis.cli.id3_cli_apply_helpers import (
    _compute_delta,
    _confirm_apply,
    _verify_apply_result,
)
from songshare_analysis.essentia import analysis_to_id3, essentia_extractor


class ProcessArgs(Protocol):
    path: str
    recursive: bool | None
    fetch_metadata: bool | None
    mb_fetch_missing: bool | None
    verbose: bool | None
    analyze: bool | None
    apply_tags: bool | None
    separate_vocals: bool | None
    apply_metadata: bool | None
    embed_cover_art: bool | None
    yes: bool | int | None


def _write_basic_sidecar(f: Path, logger: Logger, verbose: bool | None = False) -> dict:
    analysis = essentia_extractor.extract_basic(f)
    try:
        sem = essentia_extractor.extract_semantic(f)
        if sem and isinstance(sem, dict):
            analysis.update(sem)
    except Exception:
        pass
    sidecar = essentia_extractor.write_analysis_sidecar(f, analysis)
    if verbose:
        logger.info("Wrote Essentia sidecar: %s", str(sidecar))
    return analysis


def _maybe_run_analysis(
    f: Path, args: ProcessArgs, logger: Logger, tags: dict | None = None
) -> None:
    if not getattr(args, "analyze", False):
        return

    existing_rhythm_keys = {
        "TXXX:rhythm_timing",
        "TXXX:rhythm_human",
        "TXXX:rhythm_machine",
    }
    if tags and any(k in tags for k in existing_rhythm_keys):
        if getattr(args, "verbose", False):
            logger.info("Skipping rhythm timing detection; tags already present")
        try:
            _write_basic_sidecar(f, logger, getattr(args, "verbose", False))
            return
        except Exception as exc:  # pragma: no cover - runtime
            logger.exception("Essentia analysis failed for %s: %s", str(f), exc)
            return

    try:
        analysis = _write_basic_sidecar(f, logger, getattr(args, "verbose", False))

        try:
            from songshare_analysis.essentia import rhythm as rhythm_mod

            beats = analysis.get("analysis", {}).get("rhythm", {}).get("beats", [])
            if beats:
                timing = rhythm_mod.detect_rhythm_timing_from_beats(beats)
                analysis.setdefault("analysis", {})
                analysis["analysis"].setdefault("rhythm", {})
                analysis["analysis"]["rhythm"]["timing"] = timing
        except Exception:
            pass

        if getattr(args, "verbose", False):
            try:
                proposed = analysis_to_id3(analysis)
                from songshare_analysis.cli.id3_cli_print import (
                    _print_proposed_metadata,
                )

                _print_proposed_metadata(proposed)
            except Exception:
                logger.exception("Failed to compute/print proposed metadata")
    except Exception as exc:  # pragma: no cover - runtime
        logger.exception("Essentia analysis failed for %s: %s", str(f), exc)


def _apply_analysis_tags(
    f: Path, args: ProcessArgs, logger: Logger, tags: dict
) -> dict[str, bool | None]:
    try:
        analysis = essentia_extractor.read_sidecar(f)
        if analysis is None:
            analysis = essentia_extractor.extract_basic(f)

        try:
            from songshare_analysis.essentia import rhythm as rhythm_mod

            beats = analysis.get("analysis", {}).get("rhythm", {}).get("beats", [])
            if beats:
                timing = rhythm_mod.detect_rhythm_timing_from_beats(beats)
                analysis.setdefault("analysis", {})
                analysis["analysis"].setdefault("rhythm", {})
                analysis["analysis"]["rhythm"]["timing"] = timing
        except Exception:
            pass

        proposed = analysis_to_id3(analysis)
        delta = _compute_delta(proposed, tags)
        if not delta:
            if getattr(args, "verbose", False):
                logger.info("No analysis-derived tags to apply for %s", str(f))
            return {"applied": False, "embed": None}

        print(f"File: {f}")  # noqa: T201
        from songshare_analysis.cli.id3_cli_print import _print_proposed_metadata

        _print_proposed_metadata(delta)

        if not _confirm_apply(args):
            print("Aborted; no changes made.")  # noqa: T201
            return {"applied": False, "embed": None}

        from songshare_analysis.cli.id3_cli_apply import (
            _apply_metadata_safe as _apply_func,
        )

        applied_ok = _apply_func(f, proposed, logger)
        applied = False
        if applied_ok:
            verified = _verify_apply_result(f, proposed, logger)
            applied = bool(verified)
        return {"applied": applied, "embed": None}
    except Exception as exc:  # pragma: no cover - runtime
        logger.exception("Failed to apply analysis tags for %s: %s", str(f), exc)
        return {"applied": False, "embed": None}
