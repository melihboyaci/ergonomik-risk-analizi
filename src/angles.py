"""
angles.py - 2D (x, y) iskelet noktalarından üç eklem açısı hesaplar. z KULLANILMAZ.

KOORDİNAT VE İŞARET KURALI
  Görüntüde x sağa, y AŞAĞI doğru artar. "Yukarı" yönü bu yüzden (0, -1)'dir.
  Kişinin baktığı yön f = +1 (sağa) veya -1 (sola); pose_extract.py burun/kalça konumundan tahmin eder.

AÇI TANIMLARI
  a) Gövde eğimi (trunk): kalça→omuz vektörünün DİKEY eksenle yaptığı işaretli açı.
        dx = (omuz_x - kalça_x) * f     -> kişinin baktığı yöne doğru yatay yer değiştirme
        dy = kalça_y - omuz_y           -> yukarı doğru dikey yer değiştirme (y aşağı olduğu için tersi)
        trunk = atan2(dx, dy)
     0° = dik, ÖNE eğilme POZİTİF (90° = yatay), GERİYE eğilme NEGATİF.
  b) Diz bükülmesi (fleksiyon)    = 180° - iç açı(kalça, diz, ayak bileği)   (0° = bacak düz)
  c) Dirsek bükülmesi (fleksiyon) = 180° - iç açı(omuz, dirsek, bilek)       (0° = kol düz)
     iç açı = orta noktadaki iki vektör arasındaki açı = atan2(|çapraz çarpım|, nokta çarpım), 0-180°.
  d) Üst kol açısı (omuz fleksiyonu, gövdeye göre): köşe omuz; omuz→kalça ekseni ile omuz→dirsek arası, öne + / geriye −.
     YALNIZCA doğrulamada kullanılır (validation_eval.py); *_angles.csv dosyalarına eklenmedi (mevcut çıktılar değişmesin diye).

VERİ TEMİZLEME
  1. Açıda kullanılan noktalardan biri bulunamadıysa ya da visibility < 0.5 ise o kare NaN (…_raw).
  2. NaN'lar lineer interpolasyonla doldurulur (…_interp); doldurulan kare sayısı raporlanır.
  3. Titremeyi azaltmak için merkezli hareketli ortalama (…_smooth, varsayılan pencere 5 kare).
  Ham (…_raw / …_interp) ve yumuşatılmış (…_smooth) seriler ayrı sütunlarda saklanır.

Kullanım:  python src/angles.py [video_adı ...] [--smooth 5]
Çıktı:     outputs/<ad>_angles.csv  ve  outputs/<ad>_angle_stats.json
"""
import argparse
import json
import sys

import numpy as np
import pandas as pd

from common import ANGLES, LANDMARK_NAMES, OUT, VIDEO_NAMES, VIS_THR
from pose_extract import SIDE_PARTS, landmarks_array


def interior_angle(a, b, c):
    """b noktasındaki iç açı (derece, 0-180). a, b, c: (n, 2) piksel koordinatları."""
    ba, bc = a - b, c - b
    cross = ba[:, 0] * bc[:, 1] - ba[:, 1] * bc[:, 0]
    dot = (ba * bc).sum(axis=1)
    return np.degrees(np.arctan2(np.abs(cross), dot))


def trunk_angle(shoulder, hip, facing_sign):
    """Gövde eğimi: işaretli, öne eğilme pozitif (bkz. dosya başı)."""
    dx = (shoulder[:, 0] - hip[:, 0]) * facing_sign
    dy = hip[:, 1] - shoulder[:, 1]
    return np.degrees(np.arctan2(dx, dy))


def upper_arm_angle(shoulder, hip, elbow, facing_sign):
    """Üst kol açısı (gövdeye göre omuz fleksiyonu): köşe = omuz; gövde ekseni (omuz→kalça) ile üst kol (omuz→dirsek) arası.
    0° = kol gövde boyunca sarkıyor; kol kişinin baktığı yöne (öne) kalkarsa POZİTİF, geriye giderse NEGATİF.
    Gövde eğik olsa da (ör. stoop) açı gövde eksenine göre ölçülür. Girdiler (n, 2) piksel koordinatları.
    İşaret: t = omuz→kalça, b = omuz→dirsek; atan2(t×b, t·b) görüntü koordinatında (y aşağı) öne kalkışta bakış yönüne
    göre negatif çıkar, bu yüzden -facing_sign ile çarpılır."""
    t, b = hip - shoulder, elbow - shoulder
    cross = t[:, 0] * b[:, 1] - t[:, 1] * b[:, 0]
    dot = (t * b).sum(axis=1)
    return -facing_sign * np.degrees(np.arctan2(cross, dot))


def upper_arm_series(df, side, facing_sign, smooth=5):
    """Landmark tablosundan üst kol açısı serisi (compute_angles ile aynı temizleme: visibility < 0.5 -> NaN,
    lineer interpolasyon, merkezli hareketli ortalama). compute_angles'ın çıktılarını DEĞİŞTİRMEZ; ayrı kullanılır.
    Döner: DataFrame(frame, upperarm_raw, upperarm_interp, upperarm_smooth)."""
    arr = landmarks_array(df)

    def pt(part):
        return arr[:, LANDMARK_NAMES.index(f"{side}_{part}")]
    sh, hip, el = pt("shoulder"), pt("hip"), pt("elbow")
    values = upper_arm_angle(sh[:, :2], hip[:, :2], el[:, :2], facing_sign)
    min_vis = np.min([p[:, 2] for p in (sh, hip, el)], axis=0)
    raw = pd.Series(np.where(min_vis >= VIS_THR, values, np.nan))
    interp = raw.interpolate(method="linear", limit_direction="both")
    return pd.DataFrame({"frame": df["frame"].to_numpy(), "upperarm_raw": raw, "upperarm_interp": interp,
                         "upperarm_smooth": interp.rolling(smooth, center=True, min_periods=1).mean()})


def _longest_run(mask):
    run = best = 0
    for v in mask:
        run = run + 1 if v else 0
        best = max(best, run)
    return best


def _series_stats(raw, interp, smooth):
    n = len(raw)
    filled = int((raw.isna() & interp.notna()).sum())
    diff = (interp - smooth).to_numpy()
    st = {"n_frames": n, "n_valid": int(raw.notna().sum()), "n_filled": filled,
          "pct_filled": 100 * filled / n, "n_unfillable": int(interp.isna().sum()),
          "longest_gap_frames": _longest_run(raw.isna().to_numpy()),
          # yumuşatmanın ne kadar değiştirdiği (titreme göstergesi)
          "rms_interp_minus_smooth_deg": float(np.sqrt(np.nanmean(diff ** 2))) if np.isfinite(diff).any() else np.nan,
          # kareden kareye ortalama |değişim|: yumuşatma bunu düşürmeli
          "jitter_interp_deg_per_frame": float(interp.diff().abs().mean()),
          "jitter_smooth_deg_per_frame": float(smooth.diff().abs().mean()),
          "std_smooth_deg": float(smooth.std()),
          "max_smooth_deg": float(smooth.max()), "min_smooth_deg": float(smooth.min())}
    st["frame_at_max"] = int(smooth.idxmax()) if smooth.notna().any() else None
    return st


def compute_angles(df, side, facing_sign, smooth=5):
    """Landmark tablosundan (piksel koordinatlı) açı tablosu ve istatistikleri üretir.
    Döner: (açı DataFrame'i, {açı_adı: istatistik sözlüğü})."""
    arr = landmarks_array(df)

    def pt(part):                                   # (kare, 3): x, y, visibility
        return arr[:, LANDMARK_NAMES.index(f"{side}_{part}")]
    sh, el, wr, hip, kn, an = (pt(p) for p in SIDE_PARTS)

    angle_defs = {   # ad: (açı değerleri, kullanılan noktalar)
        "trunk": (trunk_angle(sh[:, :2], hip[:, :2], facing_sign), (sh, hip)),
        "knee": (180 - interior_angle(hip[:, :2], kn[:, :2], an[:, :2]), (hip, kn, an)),
        "elbow": (180 - interior_angle(sh[:, :2], el[:, :2], wr[:, :2]), (sh, el, wr)),
    }
    out = pd.DataFrame({"frame": df["frame"].to_numpy(), "t_sec": df["t_sec"].to_numpy()})
    stats = {}
    for name in ANGLES:
        values, pts = angle_defs[name]
        min_vis = np.min([p[:, 2] for p in pts], axis=0)       # NaN (landmark yok) -> NaN kalır
        raw = pd.Series(np.where(min_vis >= VIS_THR, values, np.nan))
        interp = raw.interpolate(method="linear", limit_direction="both")
        smoothed = interp.rolling(smooth, center=True, min_periods=1).mean()
        out[f"{name}_raw"], out[f"{name}_interp"], out[f"{name}_smooth"] = raw, interp, smoothed
        out[f"{name}_filled"] = raw.isna() & interp.notna()
        stats[name] = _series_stats(raw, interp, smoothed)
    return out, stats


def process(name, smooth):
    lm_path, meta_path = OUT / f"{name}_landmarks.csv", OUT / f"{name}_meta.json"
    if not lm_path.exists() or not meta_path.exists():
        print(f"{name}: önce `python src/pose_extract.py {name}` çalıştırılmalı.")
        return None
    df = pd.read_csv(lm_path)
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    angles, stats = compute_angles(df, meta["side"], meta["facing_sign"], smooth)
    angles.to_csv(OUT / f"{name}_angles.csv", index=False, float_format="%.3f")
    stats["_meta"] = {"side": meta["side"], "facing": meta["facing"], "smooth_window_frames": smooth, "fps": meta["fps"]}
    (OUT / f"{name}_angle_stats.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")

    print(f"\n=== {name} (taraf: {meta['side']}, bakış: {meta['facing']}, pencere: {smooth} kare)")
    for a in ANGLES:
        s = stats[a]
        print(f"  {a:6s} doldurulan kare: {s['n_filled']}/{s['n_frames']} ({s['pct_filled']:.1f}%), "
              f"en uzun boşluk: {s['longest_gap_frames']} kare | maks (yumuşak): {s['max_smooth_deg']:.1f}° | "
              f"ham-yumuşak RMS: {s['rms_interp_minus_smooth_deg']:.2f}° | "
              f"titreme (°/kare) ham {s['jitter_interp_deg_per_frame']:.2f} -> yumuşak {s['jitter_smooth_deg_per_frame']:.2f}")
        if s["n_unfillable"]:
            print(f"    UYARI: {s['n_unfillable']} kare doldurulamadı (hiç geçerli ölçüm yok).")
    return stats


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*", default=VIDEO_NAMES)
    ap.add_argument("--smooth", type=int, default=5, help="hareketli ortalama pencere boyu (kare)")
    args = ap.parse_args(argv)
    done = [n for n in args.names if process(n, args.smooth) is not None]
    return 0 if done else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
