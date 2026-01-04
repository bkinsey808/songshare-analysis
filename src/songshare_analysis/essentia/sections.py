from __future__ import annotations

from pathlib import Path

from .utils import _essentia_import


def extract_sections(audio_path: Path) -> dict:
    """Return a compact list of sections."""
    essentia, es = _essentia_import()

    loader = es.MonoLoader(filename=str(audio_path))
    audio = loader()

    sections: list[dict] = []

    try:
        if hasattr(es, "Segmentation"):
            try:
                seg = es.Segmentation()
                segs = seg(audio)
                for s in segs:
                    if isinstance(s, (list, tuple)) and len(s) >= 2:
                        sections.append({"start": float(s[0]), "end": float(s[1])})
            except Exception:
                sections = []

        if not sections:
            duration = float(len(audio)) / 44100.0 if len(audio) > 0 else 0.0
            sections = [{"start": 0.0, "end": duration, "label": "full"}]
    except Exception:
        sections = [{"start": 0.0, "end": 0.0, "label": "unknown"}]

    return {"sections": sections}
