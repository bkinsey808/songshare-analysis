from __future__ import annotations

from pathlib import Path


def _try_panns_semantic(audio_path: Path) -> dict | None:
    try:
        from songshare_analysis.essentia.analysis_to_tags import (
            compute_panns_deciles,  # type: ignore
        )
        from songshare_analysis.panns.panns import infer_genre_panns  # type: ignore
    except Exception:
        return None

    try:
        res = infer_genre_panns(audio_path)
    except Exception:
        return None

    try:
        res["panns_deciles"] = compute_panns_deciles(res)
    except Exception:
        pass

    try:
        probs_dict = res.get("probs_dict")
        if not probs_dict:
            labels = res.get("labels") or []
            probs = res.get("probs") or []
            if labels and probs and len(labels) == len(probs):
                probs_dict = dict(zip(labels, probs, strict=True))

        if isinstance(probs_dict, dict) and probs_dict:
            sorted_items = sorted(
                probs_dict.items(), key=lambda kv: float(kv[1]), reverse=True
            )
            res["probs_dict"] = dict(sorted_items)
            res["labels"] = [k for k, _ in sorted_items]
            res["probs"] = [v for _, v in sorted_items]
    except Exception:
        pass

    return {"semantic": {"genre": res}}


def extract_semantic(audio_path: Path) -> dict:
    panns_result = _try_panns_semantic(audio_path)
    if panns_result is not None:
        return panns_result

    try:
        from .utils import _essentia_import

        essentia, es = _essentia_import()
        if hasattr(es, "MusicExtractor"):
            with __import__("contextlib").suppress(Exception):
                me = es.MusicExtractor()
                pool = me(audio_path)
            if pool is not None:
                genre_top = pool.get("genre.top") or pool.get("genre")
                top_conf = pool.get("genre.top_confidence") or pool.get(
                    "genre_confidence", None
                )
                if genre_top:
                    genre_dict = {
                        "provenance": {
                            "model": "essentia_music_extractor",
                            "version": getattr(essentia, "__version__", None),
                        },
                        "top": genre_top,
                        "top_confidence": (
                            float(top_conf) if top_conf is not None else 0.0
                        ),
                    }
                    return {"semantic": {"genre": genre_dict}}
    except Exception:
        pass

    return {"semantic": {"genre": {}}}
