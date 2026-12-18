"""
export_comparison_frames.py - Karşılaştırma deneyi (rapor 5.2) için KÖR değerlendirme malzemesi.

Her video için uygulamanın REBA sekmesinde seçeceği riskli kareleri (aynı seçim fonksiyonu) İSKELETSİZ PNG
olarak ve elle doldurulacak boş bir REBA formu (CSV) olarak dışa aktarır. Sistem açıları ve puanları bu
dosyalara YAZILMAZ; değerlendirici programın sonucunu görmeden puanlar.

Çıktı: outputs/final/karsilastirma/
  kareler/<video>_kare<no>.png    yüz bulanıklaştırılmış (--yuz-acik ile kapatılabilir), iskeletsiz
  reba_formu.csv                  satır = kare; madde sütunları boş
  secim.json                      hangi karelerin hangi ayarla seçildiği (puan içermez)

Kullanım:
  python scripts/export_comparison_frames.py squat stoop
  python scripts/export_comparison_frames.py videos/yeni.mp4 --n 5 --kalibrasyon otomatik
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import analysis as an  # noqa: E402
from common import find_video, imwrite  # noqa: E402
from pose_extract import landmarks_array  # noqa: E402

OUT_DIR = an.FINAL / "karsilastirma"
FORM_COLUMNS = ["video", "kare", "zaman_s", "goruntu", "degerlendirici",
                "govde", "boyun", "bacak", "ust_kol", "alt_kol", "bilek",
                "yuk_kuvvet", "kavrama", "aktivite", "reba_toplam", "baslangic_saat", "bitis_saat", "not"]
FORM_HELP = ("Madde puanlarını REBA çalışma sayfasına göre yazın: govde 1-5 (düzeltme dahil), boyun 1-3, bacak 1-4 "
             "(diz ek puanı dahil), ust_kol 1-6, alt_kol 1-2, bilek 1-3, yuk_kuvvet 0-3, kavrama 0-3, aktivite 0-3, "
             "reba_toplam 1-15 (Tablo C + aktivite). Süre: ilk kareye başladığınız ve son kareyi bitirdiğiniz saati "
             "SS:DD:ss biçiminde ilk satıra yazmanız yeterli.")


def resolve(v):
    p = Path(v)
    return p if p.exists() else find_video(v)


def offset_for(series, mode, fps):
    if mode == "kapali":
        return 0.0, "kapalı"
    if mode == "ilk3":
        off, _, warn = an.calibration_from_range(series, 0, 3)
        return off, "ilk 3 s" + (f" (UYARI: {warn})" if warn else "")
    if mode == "standing":
        ref = find_video("standing")
        if ref is not None:
            lm, meta, _ = an.load_or_extract(ref)
            return float(an.compute_series(lm, meta)["trunk"].mean()), "standing videosu ortalaması"
    off, _, win, warn = an.calibration_auto(series, fps=fps)
    return off, f"otomatik {win}" if win else f"otomatik ({warn})"


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("videos", nargs="+")
    ap.add_argument("--n", type=int, default=4, help="video başına kare sayısı (3-5)")
    ap.add_argument("--sep", type=float, default=1.5, help="kareler arası en az süre (s)")
    ap.add_argument("--kalibrasyon", choices=["standing", "otomatik", "ilk3", "kapali"], default="standing",
                    help="riskli kare seçiminde kullanılacak gövde kalibrasyonu (uygulamadakiyle aynı seçilmeli)")
    ap.add_argument("--yuz-acik", action="store_true", help="yüzleri bulanıklaştırma")
    args = ap.parse_args(argv)

    img_dir = OUT_DIR / "kareler"
    img_dir.mkdir(parents=True, exist_ok=True)
    rows, manifest = [], {"olusturma": datetime.now().isoformat(timespec="seconds"), "n": args.n, "sep_s": args.sep,
                          "kalibrasyon": args.kalibrasyon, "videolar": {}}
    for v in args.videos:
        path = resolve(v)
        if path is None:
            print(f"Video bulunamadı: {v}")
            return 1
        lm, meta, src = an.load_or_extract(path, progress=print)
        series = an.compute_series(lm, meta)
        off, note = offset_for(series, args.kalibrasyon, meta["fps"])
        picks = an.risky_frames(series, off, n=args.n, min_sep_s=args.sep)
        arr = landmarks_array(lm)
        for i in picks:
            img = an.read_frame(path, i)
            if not args.yuz_acik:
                an.blur_faces(img, arr[i])
            name = f"{path.stem}_kare{i}.png"
            imwrite(img_dir / name, img)
            rows.append({"video": path.name, "kare": int(i), "zaman_s": round(float(series.loc[i, "t_sec"]), 3),
                         "goruntu": f"kareler/{name}"})
        manifest["videolar"][path.name] = {"kareler": [int(i) for i in picks], "kalibrasyon": note,
                                           "poz_kaynagi": src}
        print(f"{path.name}: {len(picks)} kare -> {img_dir}  (kalibrasyon: {note})")

    form = pd.DataFrame(rows).reindex(columns=FORM_COLUMNS)
    form_path = OUT_DIR / "reba_formu.csv"
    if form_path.exists():
        form_path = OUT_DIR / f"reba_formu_{datetime.now():%Y%m%d_%H%M%S}.csv"
        print(f"Mevcut form korunuyor; yeni form: {form_path.name}")
    form.to_csv(form_path, index=False, encoding="utf-8-sig")
    manifest["form_aciklama"] = FORM_HELP
    (OUT_DIR / "secim.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Form: {form_path}\n{FORM_HELP}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
