from __future__ import annotations

from pathlib import Path

from .utils import _essentia_import, _freq_to_midi, _midi_to_note


def extract_vocals(vocals_path: Path) -> dict:
    """Analyze an already-separated vocals stem and return a compact summary."""
    essentia, es = _essentia_import()

    loader = es.MonoLoader(filename=str(vocals_path))
    audio = loader()

    presence = None
    median_midi = None
    median_note = None

    try:
        if hasattr(es, "PredominantPitchMelodia"):
            try:
                ppm = es.PredominantPitchMelodia()
                pitch, _ = ppm(audio)
                voiced = [float(p) for p in pitch if p and p > 0.0]
                presence = float(len(voiced)) / (len(pitch) or 1)
                if voiced:
                    import statistics

                    med = statistics.median(voiced)
                    midi = _freq_to_midi(med)
                    median_midi = midi
                    median_note = _midi_to_note(midi)
            except Exception:
                presence = None
        else:
            presence = None
    except Exception:
        presence = None

    return {
        "vocals": {
            "presence": presence,
            "median_midi": median_midi,
            "median_note": median_note,
        }
    }
