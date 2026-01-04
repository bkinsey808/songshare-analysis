from __future__ import annotations

from pathlib import Path

from .utils import _essentia_import


def extract_basic(audio_path: Path) -> dict:
    """Run a minimal Essentia extraction (bpm, beats, centroid).

    Returns a small dict suitable for the JSON sidecar."""
    essentia, es = _essentia_import()

    loader = es.MonoLoader(filename=str(audio_path))
    audio = loader()

    # Rhythm
    try:
        re = es.RhythmExtractor2013(method="multifeature")
        res = re(audio)
        bpm = float(res[0]) if len(res) > 0 else None
        beats = list(map(float, res[1])) if len(res) > 1 else []
        beat_conf = float(res[2]) if len(res) > 2 else None
    except Exception:
        bpm = None
        beats = []
        beat_conf = None

    # Centroid example
    try:
        centroid = None
        c = es.Centroid(range=float(44100) / 2.0)
        windowed = es.Windowing(type="hann")(audio[:2048])
        spectrum = es.Spectrum(size=2048)(windowed)
        centroid = float(c(spectrum))
    except Exception:
        centroid = None

    analysis = {
        "version": "0.1",
        "provenance": {
            "tool": "essentia",
            "version": getattr(essentia, "__version__", None),
        },
        "analysis": {
            "rhythm": {"bpm": bpm, "beats": beats, "beat_cv": beat_conf},
            "spectral": {"centroid": centroid},
        },
    }
    return analysis
