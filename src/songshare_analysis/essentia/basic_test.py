from pathlib import Path

from songshare_analysis.essentia.basic import extract_basic


def _make_fake_es_happy():  # noqa: C901 (test helper)

    class FakeRE:
        def __init__(self, method=None):
            pass

        def __call__(self, audio):
            return (120.0, [0, 0.5, 1.0], 0.25)

    class FakeCentroid:
        def __init__(self, range=None):
            pass

        def __call__(self, spectrum):
            return 0.42

    class FakeWindowing:
        def __init__(self, type=None):
            pass

        def __call__(self, arr):
            return arr[:2048]

    class FakeSpectrum:
        def __init__(self, size=None):
            pass

        def __call__(self, w):
            return [1.0] * 1024

    class FakeES:
        def MonoLoader(self, filename=None):
            class L:
                def __call__(self):
                    return [0.0] * 44100

            return L()

        RhythmExtractor2013 = FakeRE
        Centroid = FakeCentroid
        Windowing = FakeWindowing
        Spectrum = FakeSpectrum

    return FakeES()


def test_extract_basic_happy_path(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(
        "songshare_analysis.essentia.basic._essentia_import",
        lambda: (None, _make_fake_es_happy()),
    )

    audio = tmp_path / "a.mp3"
    audio.write_text("")

    res = extract_basic(audio)

    assert "analysis" in res
    assert res["analysis"]["rhythm"]["bpm"] == 120.0
    assert res["analysis"]["rhythm"]["beats"] == [0, 0.5, 1.0]
    assert res["analysis"]["spectral"]["centroid"] == 0.42


def _make_fake_es_failing():  # noqa: C901 (test helper)
    def windowing(type=None):
        def inner(x):
            return x

        return inner

    def spectrum(size=None):
        def inner(x):
            return x

        return inner

    class FakeRE:
        def __init__(self, method=None):
            pass

        def __call__(self, audio):
            raise Exception("boom")

    class FakeC:
        def __init__(self, range=None):
            pass

        def __call__(self, s):
            raise Exception("centroid fail")

    class FakeES:
        def MonoLoader(self, filename=None):
            class L:
                def __call__(self):
                    return [0.0] * 44100

            return L()

        RhythmExtractor2013 = FakeRE
        Centroid = FakeC
        Windowing = staticmethod(windowing)
        Spectrum = staticmethod(spectrum)

    return FakeES()


def test_extract_basic_fallback(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(
        "songshare_analysis.essentia.basic._essentia_import",
        lambda: (None, _make_fake_es_failing()),
    )

    audio = tmp_path / "a.mp3"
    audio.write_text("")

    res = extract_basic(audio)

    assert res["analysis"]["rhythm"]["bpm"] is None
    assert res["analysis"]["rhythm"]["beats"] == []
    assert res["analysis"]["spectral"]["centroid"] is None
