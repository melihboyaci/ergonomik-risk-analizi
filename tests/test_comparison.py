"""Karşılaştırma araçlarının testi: dışa aktarılan form sistem puanı içermemeli; karşılaştırma doğru hesaplamalı.
Burada kullanılan 'elle' puanlar YAPAY test verisidir (gerçek değerlendirme değildir) ve tmp klasörüne yazılır."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
sys.path.insert(0, str(ROOT / "scripts"))
import compare_reba  # noqa: E402
from export_comparison_frames import FORM_COLUMNS  # noqa: E402


def test_form_has_no_system_results():
    # form yalnızca kimlik sütunları + ELLE doldurulacak boş madde sütunları içerir; sistem açısı/puanı yok
    banned = {"trunk", "upper_arm", "elbow", "knee", "flags", "angle", "aci", "sistem", "program"}
    assert not any(b in c for c in FORM_COLUMNS for b in banned)


def test_compare_synthetic(tmp_path):
    form = pd.DataFrame([
        {"video": "squat.mp4", "kare": 10, "govde": 3, "boyun": 1, "bacak": 3, "ust_kol": 2, "alt_kol": 2, "bilek": 1,
         "yuk_kuvvet": 0, "kavrama": 0, "aktivite": 0, "reba_toplam": 5, "baslangic_saat": "10:00:00", "bitis_saat": ""},
        {"video": "squat.mp4", "kare": 20, "govde": 2, "boyun": 1, "bacak": 1, "ust_kol": 1, "alt_kol": 1, "bilek": 1,
         "yuk_kuvvet": 0, "kavrama": 0, "aktivite": 0, "reba_toplam": 2, "baslangic_saat": "", "bitis_saat": "10:04:30"},
        {"video": "squat.mp4", "kare": 30},          # doldurulmamış satır yok sayılmalı
    ]).reindex(columns=FORM_COLUMNS)
    form_path = tmp_path / "form.csv"
    form.to_csv(form_path, index=False, encoding="utf-8-sig")
    prog = pd.DataFrame([
        {"kare": 10, "trunk": 3, "neck": 1, "legs": 3, "upper_arm": 2, "lower_arm": 2, "wrist": 1, "load": 0,
         "coupling": 0, "activity": 0, "reba": 5, "risk_level": "Orta"},
        {"kare": 20, "trunk": 3, "neck": 1, "legs": 1, "upper_arm": 1, "lower_arm": 1, "wrist": 1, "load": 0,
         "coupling": 0, "activity": 0, "reba": 2, "risk_level": "Düşük"},
    ])
    prog_path = tmp_path / "squat_20261220_101010_reba.csv"
    prog.to_csv(prog_path, index=False)
    (tmp_path / "squat_20261220_101010_ozet.json").write_text(json.dumps({"degerlendirme_suresi_s": 90}), encoding="utf-8")
    out = tmp_path / "out"
    r = subprocess.run([PY, str(ROOT / "scripts" / "compare_reba.py"), "--form", str(form_path), "--program",
                        str(prog_path), "--program-ozet", str(tmp_path / "squat_20261220_101010_ozet.json"),
                        "--out", str(out)], capture_output=True, text=True, encoding="utf-8",
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert r.returncode == 0, r.stderr
    s = pd.read_csv(out / "karsilastirma_ozet.csv", encoding="utf-8-sig").set_index("madde")
    assert s.loc["Gövde", "ayni"] == 1 and s.loc["Gövde", "pm1"] == 2 and s.loc["Gövde", "n"] == 2
    assert s.loc["REBA toplam", "ayni"] == 2
    assert s.loc["Risk düzeyi", "ayni"] == 2
    t = pd.read_csv(out / "karsilastirma_sure.csv", encoding="utf-8-sig").iloc[0]
    assert t["elle_s"] == 270 and t["program_s"] == 90
    assert (out / "karsilastirma.png").exists()


def test_parse_clock():
    assert compare_reba.parse_clock("09:05") is not None
    assert compare_reba.parse_clock("") is None
