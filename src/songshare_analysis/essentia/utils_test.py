import importlib

import pytest

from songshare_analysis.essentia import utils


def test_essentia_import_missing(monkeypatch):
    monkeypatch.setattr(
        importlib,
        "import_module",
        lambda name: (_ for _ in ()).throw(ImportError("nope")),
    )
    with pytest.raises(RuntimeError):
        utils._essentia_import()


def test_suppress_essentia_output(monkeypatch):
    # Ensure no exceptions when calling suppression helpers even if essentia is missing
    monkeypatch.setattr(
        utils,
        "_essentia_import",
        lambda: (_ for _ in ()).throw(RuntimeError("no essentia")),
    )
    utils._suppress_essentia_output()
    utils._suppress_essentia_info()
