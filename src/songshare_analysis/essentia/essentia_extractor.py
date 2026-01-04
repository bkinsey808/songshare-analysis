"""Facade module: re-export useful extractor functions from
smaller, focused modules to keep a stable import surface for callers.

This file is intentionally short and simply re-exports functions that were
previously defined in the monolithic `essentia_extractor.py`.
"""

from __future__ import annotations

from .basic import extract_basic
from .sections import extract_sections
from .semantic import extract_semantic
from .sidecar import read_sidecar, write_analysis_sidecar
from .tonal import extract_tonal
from .vocals import extract_vocals

__all__ = [
    "extract_basic",
    "extract_tonal",
    "extract_sections",
    "extract_semantic",
    "extract_vocals",
    "write_analysis_sidecar",
    "read_sidecar",
]
