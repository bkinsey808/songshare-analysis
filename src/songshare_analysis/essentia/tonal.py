from __future__ import annotations

from pathlib import Path
from typing import Any

from .utils import _call_music_extractor, _essentia_import


def _compute_hpcp_chroma(es: Any, audio_in: Any) -> dict:
    try:
        w = es.Windowing(type="hann")(audio_in[:2048])
        s = es.Spectrum(size=2048)(w)
        h = es.HPCP(size=12)(s)

        total = float(sum(h)) or 1.0
        labels = [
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
        chroma = {lab: float(v) / total for lab, v in zip(labels, h, strict=True)}
        return chroma
    except Exception:
        return {}


def _try_tuning(es: Any, audio_in: Any) -> dict | None:
    if not hasattr(es, "TuningFrequency"):
        return None
    try:
        tf = es.TuningFrequency()(audio_in)
        return {"reference_hz": float(tf)}
    except Exception:
        return None


def extract_tonal(audio_path: Path) -> dict:
    """Compact tonal extraction summary: key, key_strength, chroma histogram,
    mfcc summary (mean/std), and tuning hint.
    """
    essentia, es = _essentia_import()

    loader = es.MonoLoader(filename=str(audio_path))
    audio = loader()

    key = None
    key_strength = None
    chroma_hist: dict = {}
    mfcc_mean: list[float] = []
    mfcc_std: list[float] = []
    tuning: dict | None = None

    try:
        if hasattr(es, "MusicExtractor"):
            me = es.MusicExtractor()
            pool = _call_music_extractor(me, audio)
            if pool is not None:
                key = pool.get("tonal.key") or pool.get("tonal.key_technical")
                key_strength = pool.get("tonal.key_strength")
                mfcc_mean = list(pool.get("mfcc.mean", [])) or list(
                    pool.get("tonal.mfcc.mean", [])
                )
                mfcc_std = list(pool.get("mfcc.std", [])) or list(
                    pool.get("tonal.mfcc.std", [])
                )
                chroma_hist = pool.get("tonal.chroma_histogram") or {}

        if not chroma_hist and hasattr(es, "HPCP"):
            chroma_hist = _compute_hpcp_chroma(es, audio)

        tuning = _try_tuning(es, audio)

    except Exception:  # pragma: no cover - environment dependent
        key = None
        key_strength = None
        chroma_hist = {}
        mfcc_mean = []
        mfcc_std = []
        tuning = None

    return {
        "tonal": {"key": key, "key_strength": key_strength},
        "chroma": chroma_hist,
        "mfcc": {"mean": mfcc_mean, "std": mfcc_std},
        "tuning": tuning,
    }
