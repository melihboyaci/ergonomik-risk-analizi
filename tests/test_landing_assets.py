"""Açılış sayfasının hazır dosyaları (app/assets/) ile kaynakları arasındaki tutarlılık. outputs/ ve videos/ depoda
olmadığı için ilgili testler bu dosyalar yoksa atlanır."""
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "app" / "assets"
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))

pytest.importorskip("cv2")
import landing_assets as la  # noqa: E402


def _load(name):
    return json.loads((ASSETS / name).read_text(encoding="utf-8"))


def test_asset_files_exist():
    for n in ("adim_2.jpg", "adim_3.jpg", "adim_4.jpg"):
        assert (ASSETS / n).stat().st_size > 10_000, n          # görseller boş/bozuk olmamalı
    for n in ("hero_stoop.json", "kanit.json"):
        assert _load(n), n


def test_level_colors_equal_app_levels():
    src = (ROOT / "app" / "app.py").read_text(encoding="utf-8")
    app_levels = {int(k): v for k, v in re.findall(r'(\d): \("[^"]+", "(#[0-9a-fA-F]{6})"', src)}
    assert app_levels == la.LEVEL_HEX


def test_hero_json_is_internally_consistent():
    h = _load("hero_stoop.json")
    assert h["video"] == "stoop.mp4" and 1 <= h["bel_puan"] <= 4 and 1 <= h["reba"] <= 15
    assert h["risk"] == la.LEVEL_NAME[h["reba_seviye"]]
    v = h["varsayimlar"]                                   # senaryo (b)
    assert (h["senaryo"], v["yuk"], v["tutus"], v["tekrar"], v["dizler"]) == ("b", "5–10 kg", "orta", "sık", "düz")


def test_kanit_json_matches_outputs():
    need = [ROOT / "outputs" / f"{v}_angle_stats.json" for v in ("squat", "stoop")]
    need.append(ROOT / "outputs" / "degradation" / "degradation_table.csv")
    if not all(p.exists() for p in need):
        pytest.skip("outputs/ yok")
    try:
        fresh = la.evidence_values()
    except FileNotFoundError:
        pytest.skip("doğrulama dosyaları yok")
    k = _load("kanit.json")
    assert fresh == k

