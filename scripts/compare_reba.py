"""
compare_reba.py - Karşılaştırma deneyi: elle doldurulan REBA formu ile programın sonucunu karşılaştırır.

Girdiler:
  --form   : export_comparison_frames.py'nin ürettiği ve elle doldurulan form (reba_formu.csv)
  --program: uygulamanın REBA sekmesinden kaydedilen CSV(ler) (outputs/final/uygulama/*_reba.csv).
             Her satır video + kare ile eşleşir; video adı dosya adından okunur (<video>_<zaman>_reba.csv).
  --program-ozet: (isteğe bağlı) aynı kaydın _ozet.json dosyaları; programdaki değerlendirme süresi buradan alınır.

Çıktılar (outputs/final/karsilastirma/):
  karsilastirma_kareler.csv : kare kare elle / program madde puanları ve farkları
  karsilastirma_ozet.csv    : madde bazında uyum (aynı, ±1), toplam puan farkı, risk düzeyi uyumu
  karsilastirma_sure.csv    : elle ve programla harcanan süre
  karsilastirma.png         : madde uyumu ve toplam puan grafiği

Kullanım:
  python scripts/compare_reba.py --form outputs/final/karsilastirma/reba_formu.csv \
      --program outputs/final/uygulama/squat_*_reba.csv --program-ozet outputs/final/uygulama/squat_*_ozet.json
"""
import argparse
import glob
import json
import re
import sys
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from reba import risk_level  # noqa: E402

OUT_DIR = ROOT / "outputs" / "final" / "karsilastirma"
# form sütunu -> program sütunu
ITEMS = {"govde": "trunk", "boyun": "neck", "bacak": "legs", "ust_kol": "upper_arm", "alt_kol": "lower_arm",
         "bilek": "wrist", "yuk_kuvvet": "load", "kavrama": "coupling", "aktivite": "activity", "reba_toplam": "reba"}
LABELS = {"govde": "Gövde", "boyun": "Boyun", "bacak": "Bacak", "ust_kol": "Üst kol", "alt_kol": "Alt kol",
          "bilek": "Bilek", "yuk_kuvvet": "Yük", "kavrama": "Kavrama", "aktivite": "Aktivite",
          "reba_toplam": "REBA toplam"}


def expand(patterns):
    files = []
    for p in patterns:
        hits = glob.glob(p)
        files += hits if hits else [p]
    return [Path(f) for f in files]


def load_program(files):
    parts = []
    for f in files:
        m = re.match(r"(.+)_\d{8}_\d{6}_reba\.csv$", f.name)
        video = (m.group(1) if m else f.stem) + ".mp4"
        d = pd.read_csv(f)
        d["video_stem"] = Path(video).stem
        parts.append(d)
    return pd.concat(parts, ignore_index=True)


def parse_clock(s):
    if not isinstance(s, str) or not s.strip():
        return None
    for fmt in ("%H:%M:%S", "%H:%M"):
        try:
            return datetime.strptime(s.strip(), fmt)
        except ValueError:
            pass
    return None


def manual_duration_s(form):
    """Elle değerlendirme süresi: formdaki ilk dolu başlangıç ile son dolu bitiş saati arası."""
    starts = [t for t in map(parse_clock, form["baslangic_saat"]) if t]
    ends = [t for t in map(parse_clock, form["bitis_saat"]) if t]
    if not starts or not ends:
        return None
    return (max(ends) - min(starts)).total_seconds()


def compare(form, prog):
    form = form.copy()
    form["video_stem"] = form["video"].map(lambda v: Path(str(v)).stem)
    m = form.merge(prog, left_on=["video_stem", "kare"], right_on=["video_stem", "kare"], how="inner",
                   suffixes=("", "_prog"))
    rows = []
    for _, r in m.iterrows():
        row = {"video": r["video"], "kare": int(r["kare"])}
        for f_col, p_col in ITEMS.items():
            e, p = pd.to_numeric(r[f_col], errors="coerce"), r[p_col]
            row[f"{f_col}_elle"], row[f"{f_col}_program"] = e, p
            row[f"{f_col}_fark"] = p - e if pd.notna(e) else np.nan
        e_tot = row["reba_toplam_elle"]
        row["risk_elle"] = risk_level(int(e_tot))[0] if pd.notna(e_tot) else None
        row["risk_program"] = r["risk_level"]
        rows.append(row)
    frames = pd.DataFrame(rows)
    summary = []
    for f_col in ITEMS:
        d = frames[f"{f_col}_fark"].dropna()
        if d.empty:
            continue
        summary.append({"madde": LABELS[f_col], "n": len(d), "ayni": int((d == 0).sum()),
                        "ayni_yuzde": round(100 * (d == 0).mean(), 1), "pm1": int((d.abs() <= 1).sum()),
                        "pm1_yuzde": round(100 * (d.abs() <= 1).mean(), 1), "ort_fark": round(d.mean(), 2),
                        "ort_mutlak_fark": round(d.abs().mean(), 2)})
    rk = frames.dropna(subset=["risk_elle"])
    if len(rk):
        same = (rk["risk_elle"] == rk["risk_program"])
        summary.append({"madde": "Risk düzeyi", "n": len(rk), "ayni": int(same.sum()),
                        "ayni_yuzde": round(100 * same.mean(), 1)})
    return frames, pd.DataFrame(summary)


def plot(summary, frames, path):
    s = summary[summary["madde"] != "Risk düzeyi"]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4), gridspec_kw={"width_ratios": [1.4, 1]})
    ax = axes[0]
    y = np.arange(len(s))
    ax.barh(y, s["pm1_yuzde"], color="#c9daf3", label="±1 içinde")
    ax.barh(y, s["ayni_yuzde"], color="#2a78d6", label="aynı")
    ax.set_yticks(y, s["madde"])
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("kare oranı (%)")
    ax.set_title("Madde puanı uyumu (program − elle)")
    ax.legend(loc="lower right", frameon=False)
    ax = axes[1]
    d = frames.dropna(subset=["reba_toplam_elle"])
    ax.scatter(d["reba_toplam_elle"], d["reba_toplam_program"], color="#eb6834", s=40, zorder=3)
    ax.plot([1, 15], [1, 15], color="#898781", ls="--", lw=1)
    ax.set_xlim(0.5, 15.5)
    ax.set_ylim(0.5, 15.5)
    ax.set_xlabel("elle REBA")
    ax.set_ylabel("program REBA")
    ax.set_title("Toplam REBA puanı")
    for a in axes:
        a.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--form", required=True)
    ap.add_argument("--program", nargs="+", required=True)
    ap.add_argument("--program-ozet", nargs="*", default=[])
    ap.add_argument("--out", default=str(OUT_DIR))
    args = ap.parse_args(argv)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    form = pd.read_csv(args.form, encoding="utf-8-sig")
    filled = form[ITEMS.keys()].apply(pd.to_numeric, errors="coerce").notna().any(axis=1)
    if not filled.any():
        print("Formda doldurulmuş satır yok; önce elle değerlendirme yapılmalı.")
        return 1
    prog = load_program(expand(args.program))
    frames, summary = compare(form[filled], prog)
    if frames.empty:
        print("Form ile program sonucu arasında eşleşen kare yok (video adı + kare numarası).")
        return 1
    frames.to_csv(out / "karsilastirma_kareler.csv", index=False, encoding="utf-8-sig")
    summary.to_csv(out / "karsilastirma_ozet.csv", index=False, encoding="utf-8-sig")

    t_manual = manual_duration_s(form)
    t_prog = 0.0
    for f in expand(args.program_ozet):
        t_prog += json.loads(Path(f).read_text(encoding="utf-8")).get("degerlendirme_suresi_s", 0) or 0
    pd.DataFrame([{"elle_s": t_manual, "program_s": t_prog if args.program_ozet else None,
                   "kare": len(frames)}]).to_csv(out / "karsilastirma_sure.csv", index=False, encoding="utf-8-sig")
    plot(summary, frames, out / "karsilastirma.png")
    print(summary.to_string(index=False))
    print(f"Süre: elle {t_manual} s, program {t_prog if args.program_ozet else 'yok'} s")
    print(f"Çıktılar: {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
