"""ID3 IO helpers moved from top-level `id3_io.py`.

Exports: read_id3, apply_metadata, and lower-level write helpers.
"""

from __future__ import annotations

import contextlib
import json
import os
from pathlib import Path
from typing import TYPE_CHECKING, Any, cast

if TYPE_CHECKING:
    # Keep type-only imports grouped and sorted for readability
    from mutagen import File as MutagenFile
    from mutagen.id3 import ID3
    from mutagen.id3._frames import TALB, TCON, TIT2, TPE1, TXXX

    # Import shared types used for typing across modules
    from ..types import ID3Like, ID3ReadResult
else:
    try:
        from mutagen import File as MutagenFile
    except ImportError:  # pragma: no cover - runtime dependency
        MutagenFile = None


# `ID3ReadResult` is defined in `songshare_analysis.types` and imported
# under TYPE_CHECKING above. See `types.py` for the authoritative shape.


def read_id3(path: Path) -> ID3ReadResult:
    """Read tags and basic metadata from ``path`` using Mutagen.

    Returns an :class:`ID3ReadResult` TypedDict with keys ``path``, ``tags``,
    and ``info``.
    """
    if MutagenFile is None:
        msg = (
            "mutagen is required to read ID3 tags. "
            "Install with `pip install mutagen`"
        )
        raise RuntimeError(msg)

    result: ID3ReadResult = {"path": str(path), "tags": {}, "info": {}}

    try:
        audio = MutagenFile(str(path))
    except Exception:  # noqa: BLE001
        audio = None

    if audio is None:
        return _read_id3_only(path)

    if getattr(audio, "tags", None):
        for k, v in audio.tags.items():
            try:
                result["tags"][str(k)] = str(v)
            except Exception:
                result["tags"][str(k)] = repr(v)

    info: dict[str, Any] = {}
    if getattr(audio, "info", None):
        info["length"] = getattr(audio.info, "length", None)
        info["bitrate"] = getattr(audio.info, "bitrate", None)
        info["sample_rate"] = getattr(audio.info, "sample_rate", None)
    result["info"] = info

    return result


def _read_id3_only(path: Path) -> ID3ReadResult:
    import importlib  # noqa: PLC0415 (dynamic import to avoid runtime dependency at module import time)

    result: ID3ReadResult = {"path": str(path), "tags": {}, "info": {}}

    try:
        id3_mod = importlib.import_module("mutagen.id3")
    except ImportError as exc:  # pragma: no cover - runtime dependency
        msg = "mutagen.id3 is required to read ID3-only files"
        raise RuntimeError(msg) from exc

    id3_ctor: type[ID3] = id3_mod.ID3
    id3 = cast("ID3Like", id3_ctor(str(path)))

    for k, v in id3.items():
        try:
            result["tags"][str(k)] = str(v)
        except Exception:  # noqa: BLE001
            result["tags"][str(k)] = repr(v)

    result["info"] = {}
    return result


# --- Writing & apply helpers ---


def apply_metadata(
    path: Path,
    proposed: dict[str, str],
    *,
    make_backup: bool = True,
) -> None:
    """Apply proposed metadata to the file at ``path``.

    Optionally creates a backup when ``make_backup`` is True.
    """
    if not proposed:
        return

    if make_backup:
        _backup_tags(path)

    suffix = path.suffix.lower()
    if suffix == ".mp3":
        _write_mp3_tags(path, proposed)
    else:
        _write_generic_tags(path, proposed)


def _backup_tags(path: Path) -> None:
    bak = path.with_suffix(path.suffix + ".tags.bak.json")
    try:
        orig = read_id3(path)
    except Exception:  # noqa: BLE001
        orig = {"path": str(path), "tags": {}, "info": {}}

    with contextlib.suppress(Exception), bak.open("w", encoding="utf8") as f:
        json.dump(orig, f, indent=2)


def _write_mp3_tags(path: Path, proposed: dict[str, str]) -> None:
    try:
        from mutagen.id3 import ID3  # noqa: PLC0415
        from mutagen.id3._frames import TALB, TCON, TIT2, TPE1, TXXX  # noqa: PLC0415
    except ImportError as exc:  # pragma: no cover - runtime dependency
        msg = "mutagen.id3 required to write tags"
        raise RuntimeError(msg) from exc

    id3_ctor: type[ID3] = ID3
    tit2_ctor: type[TIT2] = TIT2
    tpe1_ctor: type[TPE1] = TPE1
    talb_ctor: type[TALB] = TALB
    tcon_ctor: type[TCON] = TCON
    txxx_ctor: type[TXXX] = TXXX

    try:
        tags = cast("ID3Like", id3_ctor(str(path)))
    except Exception:  # noqa: BLE001
        tags = cast("ID3Like", id3_ctor())

    _add_common_mp3_frames(tags, proposed, tit2_ctor, tpe1_ctor, talb_ctor, tcon_ctor)
    _add_txxx_frames(tags, proposed, txxx_ctor)
    _save_tags_with_fallback(tags, path)


def _add_common_mp3_frames(
    tags: "ID3Like",
    proposed: dict[str, str],
    tit2_ctor: type[object],
    tpe1_ctor: type[object],
    talb_ctor: type[object],
    tcon_ctor: type[object],
) -> None:  # noqa: PLR0913 (function intentionally accepts multiple ctor types)
    def _has_value(frame_key: str) -> bool:
        try:
            existing = tags.get(frame_key)
            return bool(existing) and bool(str(existing).strip())
        except Exception:  # noqa: BLE001
            return False

    def _maybe_add_or_propose(frame_key: str, ctor: type[object]) -> None:
        if not proposed.get(frame_key):
            return
        if _has_value(frame_key):
            try:
                existing = str(tags.get(frame_key))
            except Exception:  # noqa: BLE001
                existing = ""
            if str(existing).strip() == str(proposed[frame_key]).strip():
                return
            proposed["TXXX:musicbrainz_proposed_" + frame_key] = proposed[frame_key]
            return
        # Construct the frame without passing an `encoding` keyword to
        # remain compatible with various Mutagen versions and stubs.
        frame = cast("Any", ctor)(text=[proposed[frame_key]])
        try:
            frame.encoding = 3
        except Exception:
            pass
        tags.add(frame)

    _maybe_add_or_propose("TIT2", tit2_ctor)
    _maybe_add_or_propose("TPE1", tpe1_ctor)
    _maybe_add_or_propose("TALB", talb_ctor)
    _maybe_add_or_propose("TCON", tcon_ctor)


def _add_txxx_frames(
    tags: "ID3Like",
    proposed: dict[str, str],
    txxx_ctor: type[object],
) -> None:
    for k, v in proposed.items():
        if k.startswith("TXXX:"):
            desc = k.split("TXXX:", 1)[1]
            # Create the frame without the `encoding` kw and set it if
            # the frame instance supports it.
            if isinstance(v, list):
                frame = cast("Any", txxx_ctor)(desc=desc, text=list(v))
            else:
                frame = cast("Any", txxx_ctor)(desc=desc, text=[v])
            try:
                frame.encoding = 3
            except Exception:
                pass
            tags.add(frame)


def _save_tags_with_fallback(tags: "ID3Like", path: Path) -> None:
    """Save tags reliably and attempt to flush to disk so writes are visible
    on unusual filesystems (WSL/NTFS mounts, network filesystems, etc).
    """
    try:
        if path.exists() and path.stat().st_size == 0:
            with path.open("wb") as f:
                f.write(b"\x00" * 128)
        tags.save(str(path))

        try:
            with path.open("r+b") as f:
                f.flush()
                os.fsync(f.fileno())
            try:
                os.sync()
            except Exception:
                pass
        except Exception:
            pass

        return
    except Exception:  # noqa: BLE001
        try:
            with path.open("r+b") as f:
                tags.save(f)
                try:
                    f.flush()
                    os.fsync(f.fileno())
                    try:
                        os.sync()
                    except Exception:
                        pass
                except Exception:
                    pass
            return
        except Exception as exc:  # pragma: no cover - runtime
            msg = "Failed to write ID3 tags"
            raise RuntimeError(msg) from exc


def _write_generic_tags(path: Path, proposed: dict[str, str]) -> None:
    audio = MutagenFile(str(path))
    if audio is None:
        msg = "Unsupported file format for writing tags"
        raise RuntimeError(msg)

    if getattr(audio, "tags", None) is None:
        audio.add_tags()

    def _maybe_set_or_propose(key: str) -> None:
        if not proposed.get(key):
            return
        try:
            existing = audio.tags.get(key)
        except Exception:  # noqa: BLE001
            existing = None
        if existing and bool(str(existing).strip()):
            audio.tags["TXXX:musicbrainz_proposed_" + key] = proposed[key]
        else:
            audio.tags[key] = proposed[key]

    _maybe_set_or_propose("TIT2")
    _maybe_set_or_propose("TPE1")
    _maybe_set_or_propose("TALB")

    for k, v in proposed.items():
        if k.startswith("TXXX:") and not audio.tags.get(k):
            audio.tags[k] = v

    audio.save()
