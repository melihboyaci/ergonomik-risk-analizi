"""Standart zaman modülü testleri: squat (4) ve stoop (6) çevrim sayısı + GZ/NZ/SZ hesabı + bant oranları."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from standard_time import CycleParams, band_time_share, detect_cycles, standard_time  # noqa: E402

OUT = ROOT / "outputs"


def _load(name):
    """Ön test çıktısı varsa onu, yoksa videodan sıfırdan poz çıkarımı (analysis.py) kullanır."""
    path = OUT / f"{name}_angles.csv"
    if path.exists() and (OUT / "standing_angles.csv").exists():
        fps = json.loads((OUT / f"{name}_meta.json").read_text(encoding="utf-8"))["fps"]
        offset = pd.read_csv(OUT / "standing_angles.csv")["trunk_smooth"].mean()
        return pd.read_csv(path)["trunk_smooth"].to_numpy() - offset, fps
    import analysis as an
    from common import find_video
    if find_video(name) is None or find_video("standing") is None:
        pytest.skip(f"{name} ve standing videoları yok")
    lm, meta, _ = an.load_or_extract(find_video(name))
    lm_s, meta_s, _ = an.load_or_extract(find_video("standing"))
    offset = an.compute_series(lm_s, meta_s)["trunk"].mean()
    return an.compute_series(lm, meta)["trunk"].to_numpy() - offset, meta["fps"]


@pytest.mark.parametrize("name,expected", [("squat", 4), ("stoop", 6)])
def test_cycle_count(name, expected):
    y, fps = _load(name)
    cyc = detect_cycles(y, fps)
    assert len(cyc) == expected
    # çevrimler sıralı ve çakışmasız, her biri tepesini içerir
    assert (cyc["start_frame"] < cyc["peak_frame"]).all() and (cyc["peak_frame"] < cyc["end_frame"]).all()
    assert (cyc["start_frame"].iloc[1:].to_numpy() >= cyc["end_frame"].iloc[:-1].to_numpy()).all()


@pytest.mark.parametrize("name,expected", [("squat", 4), ("stoop", 6)])
def test_cycle_count_robust_to_params(name, expected):
    y, fps = _load(name)
    for prom in (10, 20, 30):
        assert len(detect_cycles(y, fps, CycleParams(prominence=prom))) == expected


def test_standard_time_formula():
    cyc = pd.DataFrame({"start_frame": [0, 120], "end_frame": [60, 240]})
    c, s = standard_time(cyc, fps=60, rating=110, allowance=0.15)
    # çevrim = başlangıçtan sonraki başlangıca (ilk: 0 -> 120 = 2 s); son tekrar eksik çevrimdir, süresi NaN ve ortalamada yok
    assert c["gz_s"].iloc[0] == 2.0 and np.isnan(c["gz_s"].iloc[1])
    assert c["tam"].tolist() == [True, False]
    assert c["egik_s"].tolist() == [1.0, 2.0]               # eğik geçen süre ayrı değer (eksik tekrar için de ölçülür)
    assert c["nz_s"].iloc[0] == pytest.approx(2.2) and c["sz_s"].iloc[0] == pytest.approx(2.53)
    assert np.isnan(c["sz_s"].iloc[1])
    assert s["n_cycles"] == 2 and s["n_full"] == 1
    assert s["sz_mean_s"] == pytest.approx(2.53) and s["gz_mean_s"] == pytest.approx(2.0)
    assert s["egik_mean_s"] == pytest.approx(1.0)           # yalnızca tam çevrimlerden
    with pytest.raises(ValueError):
        standard_time(cyc, fps=60, rating=0)


def test_cycle_is_start_to_next_start_and_last_to_its_end():
    cyc = pd.DataFrame({"start_frame": [10, 100, 200], "end_frame": [50, 150, 230]})
    c, _ = standard_time(cyc, fps=10)
    assert c["cycle_end_frame"].tolist() == [100, 200, 230]
    assert c["gz_s"].iloc[:2].tolist() == [9.0, 10.0] and np.isnan(c["gz_s"].iloc[2])
    assert c["egik_s"].tolist() == [4.0, 5.0, 3.0]
    assert (c["gz_s"].iloc[:2] >= c["egik_s"].iloc[:2]).all()   # bekleme dahil çevrim, eğik süreden kısa olamaz


def test_incomplete_last_cycle_is_excluded_from_mean_and_standard_time():
    cyc = pd.DataFrame({"start_frame": [0, 100, 200], "end_frame": [40, 150, 230]})
    c, s = standard_time(cyc, fps=10, rating=100, allowance=0.2)
    assert s["n_cycles"] == 3 and s["n_full"] == 2
    assert s["gz_mean_s"] == pytest.approx(10.0)             # (10 + 10) / 2; son tekrarın 3 s'si girmez
    assert s["sz_mean_s"] == pytest.approx(12.0)
    assert s["egik_mean_s"] == pytest.approx(4.5)            # (4 + 5) / 2
    one, s1 = standard_time(pd.DataFrame({"start_frame": [0], "end_frame": [40]}), fps=10)
    assert s1["n_full"] == 0 and np.isnan(s1["gz_mean_s"]) and np.isnan(s1["sz_mean_s"])


@pytest.mark.parametrize("name", ["squat", "stoop"])
def test_detected_cycles_cover_start_to_next_start(name):
    y, fps = _load(name)
    cyc = detect_cycles(y, fps)
    assert cyc["cycle_end_frame"].iloc[:-1].tolist() == cyc["start_frame"].iloc[1:].tolist()
    assert cyc["cycle_end_frame"].iloc[-1] == cyc["end_frame"].iloc[-1]
    assert cyc["tam"].tolist() == [True] * (len(cyc) - 1) + [False]
    c, s = standard_time(cyc, fps)
    assert s["n_full"] == len(cyc) - 1 and s["gz_mean_s"] > s["egik_mean_s"]
    assert c["gz_s"].iloc[:-1].gt(5).all()                   # tam çevrimler bekleme dahil, eğik süreden uzun


def test_synthetic_cycles():
    fps = 30
    t = np.arange(0, 20, 1 / fps)
    y = 45 * np.clip(np.sin(2 * np.pi * t / 5), 0, None)          # 4 tepe, aralarında dik bekleme
    cyc = detect_cycles(y, fps)
    assert len(cyc) == 4
    assert cyc["peak_deg"].round(0).eq(45).all()


def test_band_share_sums_to_100():
    y = np.array([0, 3, 10, 30, 70, -25, 50, 2])
    b = band_time_share(y, fps=1)
    assert b["oran_yuzde"].sum() == pytest.approx(100)
    assert b.set_index("puan")["kare"].to_dict() == {1: 3, 2: 1, 3: 3, 4: 1}
