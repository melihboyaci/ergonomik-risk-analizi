"""
reba_eval.py - REBA modülünün çıktıları (mevcut ön test dosyalarını DEĞİŞTİRMEZ, yalnızca okur):

  outputs/final/reba_ornekler.csv : elle hesaplanmış örnek duruşlar (girdi + madde/A/B/C/toplam puanlar),
                                    çevrim içi REBA hesaplayıcısıyla karşılaştırma için
  outputs/final/reba_uyum.csv     : 49 doğrulama karesinde (kişi 1) gövde, üst kol, alt kol madde puanlarının ve
                                    toplam puanın program/elle uyumu; kalibresiz ve kalibreli; aynı ve ±1 sayısı
  outputs/final/reba_uyum_kareler.csv : kare kare puanlar (kontrol için)

Toplam puan için ölçülmeyen maddeler SABİT varsayılır: boyun 1, bacak 1 (diz ek puanı 0), bilek 1, yük 0,
kavrama 0, aktivite 0. Böylece toplamdaki fark yalnızca gövde, üst kol ve alt kol açılarından gelir.
Kalibrasyon ofseti, rapordaki gibi standing videosunun yumuşatılmış gövde açısı ortalamasıdır.

Kullanım:  python src/reba_eval.py
"""
import sys

import numpy as np
import pandas as pd

from common import OUT, read_manual_csv
from reba import RebaInput, score, score_dict
from reba_examples import EXAMPLES

FINAL = OUT / "final"
VAL = OUT / "validation"


def calibration_offset():
    """Kişi 1 kalibrasyon ofseti = standing videosunun yumuşatılmış gövde açısı ortalaması (rapor 3.6)."""
    return float(pd.read_csv(OUT / "standing_angles.csv")["trunk_smooth"].mean())


def load_frames():
    """49 doğrulama karesi: gövde/dirsek (manual_angles*.csv) + üst kol (validation_upper_arm_frames.csv)."""
    base = read_manual_csv(VAL / "manual_angles.csv").assign(set="temel")
    extra = read_manual_csv(VAL / "manual_angles_extra.csv").assign(set="ek")
    cols = ["set", "video", "frame_idx", "trunk_manual_deg", "trunk_sys_deg", "elbow_manual_deg", "elbow_sys_deg"]
    df = pd.concat([base[cols], extra[cols]], ignore_index=True)
    ua = pd.read_csv(VAL / "validation_upper_arm_frames.csv")[["video", "frame_idx", "upperarm_manual_deg", "upperarm_sys_deg"]]
    df = df.merge(ua, on=["video", "frame_idx"], how="left", validate="one_to_one")
    if df[["upperarm_manual_deg", "upperarm_sys_deg"]].isna().any().any():
        raise ValueError("Bazı karelerde üst kol açısı eşleşmedi")
    return df


def frame_scores(df, offset):
    rows = []
    for r in df.itertuples():
        def tot(trunk, ua, el):
            return score(RebaInput(trunk_deg=trunk, upper_arm_deg=ua, elbow_deg=el, knee_add_user=0))
        man = tot(r.trunk_manual_deg, r.upperarm_manual_deg, r.elbow_manual_deg)
        raw = tot(r.trunk_sys_deg, r.upperarm_sys_deg, r.elbow_sys_deg)
        cal = tot(r.trunk_sys_deg - offset, r.upperarm_sys_deg, r.elbow_sys_deg)
        rows.append({"set": r.set, "video": r.video, "frame_idx": r.frame_idx,
                     "trunk_manual_deg": r.trunk_manual_deg, "trunk_sys_deg": r.trunk_sys_deg,
                     "trunk_sys_cal_deg": r.trunk_sys_deg - offset,
                     "upperarm_manual_deg": r.upperarm_manual_deg, "upperarm_sys_deg": r.upperarm_sys_deg,
                     "elbow_manual_deg": r.elbow_manual_deg, "elbow_sys_deg": r.elbow_sys_deg,
                     **{f"{k}_elle": man[k] for k in ("trunk", "upper_arm", "lower_arm", "reba")},
                     **{f"{k}_ham": raw[k] for k in ("trunk", "upper_arm", "lower_arm", "reba")},
                     **{f"{k}_kalibre": cal[k] for k in ("trunk", "upper_arm", "lower_arm", "reba")}})
    return pd.DataFrame(rows)


def agreement(fs):
    out = []
    names = {"trunk": "Gövde", "upper_arm": "Üst kol", "lower_arm": "Alt kol", "reba": "Toplam (diğerleri sabit)"}
    for variant in ("ham", "kalibre"):
        for k, label in names.items():
            d = fs[f"{k}_{variant}"] - fs[f"{k}_elle"]
            n = len(d)
            same, pm1 = int((d == 0).sum()), int((d.abs() <= 1).sum())
            out.append({"sistem": "kalibresiz" if variant == "ham" else "kalibreli", "madde": label, "n": n,
                        "ayni": same, "ayni_yuzde": round(100 * same / n, 1),
                        "pm1": pm1, "pm1_yuzde": round(100 * pm1 / n, 1),
                        "program_yuksek": int((d > 0).sum()), "program_dusuk": int((d < 0).sum())})
    return pd.DataFrame(out)


def main():
    FINAL.mkdir(parents=True, exist_ok=True)
    ex = []
    for name, desc, inp, _ in EXAMPLES:
        ex.append({"ornek": name, "aciklama": desc, **score_dict(inp)})
    pd.DataFrame(ex).to_csv(FINAL / "reba_ornekler.csv", index=False, encoding="utf-8-sig")
    print(f"{len(ex)} örnek -> {FINAL / 'reba_ornekler.csv'}")

    offset = calibration_offset()
    fs = frame_scores(load_frames(), offset)
    fs.to_csv(FINAL / "reba_uyum_kareler.csv", index=False, encoding="utf-8-sig", float_format="%.2f")
    ag = agreement(fs)
    ag.insert(0, "kalibrasyon_ofseti_deg", round(offset, 2))
    ag.to_csv(FINAL / "reba_uyum.csv", index=False, encoding="utf-8-sig")
    print(f"kalibrasyon ofseti: {offset:.2f}°, kare: {len(fs)}")
    print(ag.to_string(index=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
