from __future__ import annotations

import logging
import os
from contextlib import contextmanager
from typing import Any

logger = logging.getLogger(__name__)


@contextmanager
def _suppress_essentia_info():
    """Temporarily raise Essentia's logger to WARNING to suppress noisy info
    messages during imports or construction."""
    log = logging.getLogger("essentia")
    prev = log.level
    try:
        log.setLevel(logging.WARNING)
        yield
    finally:
        log.setLevel(prev)


@contextmanager
def _suppress_essentia_output():
    """Silence low-level native output by re-routing stdout/stderr to /dev/null."""
    devnull_fd = os.open(os.devnull, os.O_WRONLY)
    saved_stdout = os.dup(1)
    saved_stderr = os.dup(2)
    try:
        os.dup2(devnull_fd, 1)
        os.dup2(devnull_fd, 2)
        yield
    finally:
        os.dup2(saved_stdout, 1)
        os.dup2(saved_stderr, 2)
        os.close(saved_stdout)
        os.close(saved_stderr)
        os.close(devnull_fd)


def _essentia_import() -> Any:
    try:
        # Lazy import to avoid hard runtime dependency for users who don't use
        # Essentia; suppress noisy logs/output during import.
        with _suppress_essentia_info(), _suppress_essentia_output():
            import essentia  # type: ignore[reportMissingImports]
            import essentia.standard as es  # type: ignore[reportMissingImports]

        return essentia, es
    except Exception as exc:  # pragma: no cover - runtime dep
        msg = (
            "Essentia is not installed or failed to import. "
            "Install via conda-forge or see docs/essentia-integration.md"
        )
        raise RuntimeError(msg) from exc


def _call_music_extractor(me_obj: Any, audio_in: Any) -> Any:
    try:
        try:
            return me_obj(audio_in)
        except Exception:
            return me_obj.extract(audio_in)
    except Exception:
        return None


def _freq_to_midi(freq: float) -> int:
    import math

    if freq <= 0:
        return 0
    return int(round(69 + 12 * math.log2(freq / 440.0)))


def _midi_to_note(m: int) -> str:
    names = [
        "C",
        "C#",
        "D",
        "D#",
        "E",
        "F",
        "F#",
        "G",
        "G#",
        "A",
        "A#",
        "B",
    ]
    octave = m // 12 - 1
    name = names[m % 12]
    return f"{name}{octave}"
