"""Üst kol −1 önerisi (öne eğilmiş, kol yerçekimiyle sarkıyor): stoop zirvelerinde önerilmeli, squat'ta (kollar
öne uzatılmış) ve dik duruşta önerilmemeli. Videolar yoksa atlanır."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))


def _load(name):
    import analysis as an
    from common import find_video
    v = find_video(name)
    if v is None:
        pytest.skip(f"{name} videosu yok")
    lm, meta, _ = an.load_or_extract(v)
    s = an.compute_series(lm, meta)
    off = an.calibration_auto(s, fps=meta["fps"])[0]
    return an, lm, meta, s, off


@pytest.mark.parametrize("frame", [102, 484, 940, 1143])
def test_stoop_peaks_suggest_arm_hanging(frame):
    an, lm, meta, s, off = _load("stoop")
    hang, from_vert = an.arm_hanging(lm, meta, frame, s["trunk"].iloc[frame] - off)
    assert hang and from_vert < 20


@pytest.mark.parametrize("frame", [84, 230, 500])   # çömelme (kollar öne), dik duruş, çömelme
def test_squat_does_not_suggest_arm_hanging(frame):
    an, lm, meta, s, off = _load("squat")
    hang, _ = an.arm_hanging(lm, meta, frame, s["trunk"].iloc[frame] - off)
    assert not hang


def test_stoop_peak_scores_before_after():
    """Stoop zirvesi (kare 102, diz 'çok bükülü' +2, diğer girdiler varsayılan): üst kol 4 -> 3, REBA 8 -> 7."""
    an, lm, meta, s, off = _load("stoop")
    r = s.iloc[102]
    before = an.frame_reba(r, off, {"knee_add_user": 2})[1]
    after = an.frame_reba(r, off, {"knee_add_user": 2, "arm_supported": True})[1]
    assert (before["upper_arm"], after["upper_arm"]) == (4, 3)
    assert (before["reba"], after["reba"]) == (8, 7)
