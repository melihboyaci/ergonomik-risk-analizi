"""
reba_uyum_kol.py - 49 doğrulama karesinde program/elle REBA uyumunu "kol sarkıyor (−1)" önerisiyle yeniden hesaplar.
src/reba_eval.py'nin kare yükleme, ofset ve uyum fonksiyonları olduğu gibi kullanılır; eski çıktılar
(reba_uyum.csv, reba_uyum_kareler.csv) değiştirilmez.

Öneri: analysis.arm_hanging (kalibre gövde > 60°, dirsek omzun altında, kol düşeyden < 20°), programın kendi
landmark'larıyla, standing ofsetiyle (−6,12°). Öneri bir karede çıkarsa iki senaryo hesaplanır:
  - "ikisi": hem elle hem program puanında −1 (değerlendirici aynı görüntüde kolun sarktığını görür)
  - "program": yalnızca program puanında −1 (elle değerlendirici düzeltmeyi uygulamazsa)
Diğer maddeler reba_eval'deki gibi sabit (boyun, bacak, bilek, yük, kavrama, aktivite).

Çıktı: outputs/final/reba_uyum_kol.csv, outputs/final/reba_uyum_kol_kareler.csv
Kullanım: .venv\\Scripts\\python scripts\\reba_uyum_kol.py
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import analysis as an                      # noqa: E402
import reba_eval as ev                     # noqa: E402
from common import find_video              # noqa: E402
from reba import RebaInput, score          # noqa: E402

KEYS = ("trunk", "upper_arm", "lower_arm", "reba")


def main():
    off = ev.calibration_offset()
    df = ev.load_frames()
    cache, rows = {}, []
    for r in df.itertuples():
        if r.video not in cache:
            lm, meta, _ = an.load_or_extract(find_video(r.video))
            cache[r.video] = (lm, meta)
        lm, meta = cache[r.video]
        hang = an.arm_hanging(lm, meta, r.frame_idx, r.trunk_sys_deg - off)[0]

        def tot(trunk, ua, el, arm):
            return score(RebaInput(trunk_deg=trunk, upper_arm_deg=ua, elbow_deg=el, knee_add_user=0, arm_supported=arm))
        man0 = tot(r.trunk_manual_deg, r.upperarm_manual_deg, r.elbow_manual_deg, False)
        man1 = tot(r.trunk_manual_deg, r.upperarm_manual_deg, r.elbow_manual_deg, hang)
        raw = tot(r.trunk_sys_deg, r.upperarm_sys_deg, r.elbow_sys_deg, hang)
        cal = tot(r.trunk_sys_deg - off, r.upperarm_sys_deg, r.elbow_sys_deg, hang)
        rows.append({"set": r.set, "video": r.video, "frame_idx": r.frame_idx, "kol_sarkiyor_onerisi": hang,
                     **{f"{k}_elle": man1[k] for k in KEYS}, **{f"{k}_elle_duzeltmesiz": man0[k] for k in KEYS},
                     **{f"{k}_ham": raw[k] for k in KEYS}, **{f"{k}_kalibre": cal[k] for k in KEYS}})
    fs = pd.DataFrame(rows)
    both = ev.agreement(fs).assign(senaryo="ikisi")
    prog = ev.agreement(fs.assign(**{f"{k}_elle": fs[f"{k}_elle_duzeltmesiz"] for k in KEYS})).assign(senaryo="program")
    ag = pd.concat([both, prog], ignore_index=True)
    ag.insert(0, "kalibrasyon_ofseti_deg", round(off, 2))
    out = ROOT / "outputs" / "final"
    fs.to_csv(out / "reba_uyum_kol_kareler.csv", index=False, encoding="utf-8-sig")
    ag.to_csv(out / "reba_uyum_kol.csv", index=False, encoding="utf-8-sig")
    print(f"ofset {off:.2f}°, kare {len(fs)}, öneri çıkan kare {int(fs.kol_sarkiyor_onerisi.sum())}")
    print(ag.to_string(index=False))


if __name__ == "__main__":
    main()
