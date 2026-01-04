from __future__ import annotations

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def write_analysis_sidecar(audio_path: Path, analysis: dict) -> Path:
    sidecar = audio_path.with_suffix(audio_path.suffix + ".analysis.json")
    try:
        with sidecar.open("w", encoding="utf8") as f:
            json.dump(analysis, f, indent=2)
    except Exception:
        logger.exception("Failed to write analysis sidecar: %s", str(sidecar))
        raise
    return sidecar


def read_sidecar(audio_path: Path) -> dict | None:
    sidecar = audio_path.with_suffix(audio_path.suffix + ".analysis.json")
    if not sidecar.exists():
        return None
    try:
        with sidecar.open("r", encoding="utf8") as f:
            return json.load(f)
    except Exception:
        logger.exception("Failed to read analysis sidecar: %s", str(sidecar))
        return None
