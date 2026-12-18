"""
cycle_definition_compare.py - Çevrim tanımı düzeltmesinin (18.12.2026) eski ve yeni ortalama sürelerini yan yana yazar.

Eski tanım: çevrim = gövdenin eşiğin üstünde olduğu bölüm (başlangıç -> bitiş); bu artık "eğik geçen süre"dir.
Yeni tanım: çevrim = bir tekrarın başlangıcından bir sonrakinin başlangıcına. Son tekrar eksik çevrimdir (sonraki başlangıç
yok): ortalamaya ve standart süreye girmez; "ara" sütunu, son tekrarın kendi bitişine kadar ölçülüp ortalamaya
katıldığı ilk düzeltmenin değeridir (karşılaştırma için).
Kod src/standard_time.py'dir; yalnızca yeni dosyalar yazılır: outputs/final/cevrim_tanimi_karsilastirma.csv ve .md
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import analysis as an                                              # noqa: E402
from common import find_video                                     # noqa: E402
from standard_time import detect_cycles, standard_time             # noqa: E402


def main():
    lm0, meta0, _ = an.load_or_extract(find_video("standing"))
    off = float(an.compute_series(lm0, meta0)["trunk"].mean())
    rows, per = [], []
    for name in ("squat", "stoop"):
        lm, meta, _ = an.load_or_extract(find_video(name))
        y = (an.compute_series(lm, meta)["trunk"] - off).to_numpy()
        c, s = standard_time(detect_cycles(y, meta["fps"]), meta["fps"])
        c.insert(0, "video", name)
        per.append(c)
        son_dahil = float(((c["cycle_end_frame"] - c["start_frame"]) / meta["fps"]).mean())   # son tekrar kendi bitişine kadar
        rows.append({"video": name, "tekrar": s["n_cycles"], "tam_cevrim": s["n_full"],
                     "eski_ort_s (eğik geçen)": round(float(c["egik_s"].mean()), 2),
                     "ara_ort_s (son tekrar dahil)": round(son_dahil, 2),
                     "yeni_ort_s (tam çevrimler)": round(s["gz_mean_s"], 2), "yeni_sd_s": round(s["gz_sd_s"], 2),
                     "yeni_egik_ort_s": round(s["egik_mean_s"], 2)})
    tab = pd.DataFrame(rows)
    out = ROOT / "outputs" / "final"
    tab.to_csv(out / "cevrim_tanimi_karsilastirma.csv", index=False, encoding="utf-8-sig")
    pd.concat(per).round(3).to_csv(out / "cevrim_tanimi_cevrimler.csv", index=False, encoding="utf-8-sig")
    md = ["# Çevrim tanımı: eski ve yeni ortalama süre", "",
          "Eski = gövdenin eşiğin üstünde olduğu (eğik geçen) bölüm. Yeni = bir tekrarın başlangıcından sonrakinin "
          "başlangıcına; son tekrar eksik çevrimdir ve ortalamaya girmez (ara = ilk düzeltme, son tekrar kendi bitişine kadar "
          "dahil). Kalibrasyon: standing ortalaması.", "",
          "| " + " | ".join(tab.columns) + " |", "|" + "---|" * len(tab.columns)]
    md += ["| " + " | ".join(str(v) for v in r) + " |" for r in tab.itertuples(index=False)]
    (out / "cevrim_tanimi_karsilastirma.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(tab.to_string(index=False))
    print(pd.concat(per)[["video", "cycle", "start_frame", "end_frame", "cycle_end_frame", "gz_s", "egik_s", "tam"]]
          .round(2).to_string(index=False))


if __name__ == "__main__":
    main()
