"""
validation_eval.py - Elle ölçülen açıları sistem açılarıyla karşılaştırır.

Girdi : outputs/validation/manual_angles.csv   (*_manual_deg doldurulmuş; varsa *_manual2_deg = 2. tur)
Çıktı : outputs/validation/validation_results.csv   açı başına n, MAE, maksimum hata, işaretli ortalama hata (bias), SD
        outputs/validation/validation_scatter.png   sistem-vs-manuel dağılım grafiği
        outputs/validation/validation_worst_frames.csv + worst/*.png   her açıda hatası en büyük 3 kare
        outputs/validation/validation_band_results.csv   açı aralığına göre (<20°, 20-60°, >60°) n, MAE, maks., bias, SD;
            temel kareler + (manual_angles_extra.csv doluysa) ek yüksek açılı kareler ve birleşik. Yukarıdaki sonuçlara dokunmaz.
        outputs/validation/validation_worst_frames_extra.csv + extra/worst/*.png   ek karelerde en kötü 3 gövde ve 3 diz karesi
        outputs/validation/validation_upper_arm_frames.csv + validation_upper_arm_results.csv   üst kol açısı (omuz–kalça–dirsek) doğrulaması:
            referans = işaretleme aracının kaydettiği ham tıklama noktalarından hesaplanır; sistem = landmark CSV'den.

Hata = sistem − manuel (işaretli). bias > 0: sistem manuelden büyük okuyor.
Boş/sayısal olmayan manuel hücreler hata vermez: o satır o açı için atlanır ve uyarı yazılır; değerlendirilen kare sayısı (n) yazılır.
MAE ana olarak yumuşatılmış sistem açısıyla (…_sys_deg) hesaplanır; tek-kare ham açıyla (…_sys_raw_deg) da raporlanır.
2. tur (…_manual2_deg) doluysa iki elle ölçüm arasındaki fark (tur2 − tur1) = ölçüm tekrarlanabilirliği de raporlanır.
En kötü kare görselleri nedeni yorumlamadan gösterir: sol = sistemin iskeleti, sağ = sizin tıkladığınız noktalar.

Kullanım:  python src/validation_eval.py
"""
import json
import sys

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from angles import upper_arm_angle, upper_arm_series
from common import ANGLES, OUT, imwrite, read_manual_csv
from plot_angles import AQUA, BLUE, INK, INK2, MUTED, ORANGE, SURFACE, style
from pose_extract import draw_skeleton, landmarks_array

VAL_DIR = OUT / "validation"
VIDEO_COLORS = {"standing": AQUA, "squat": ORANGE, "stoop": BLUE}
LABELS = {"trunk": "Gövde eğimi", "knee": "Diz bükülmesi", "elbow": "Dirsek bükülmesi"}
N_WORST = 3


def error_stats(err):
    return {"n": len(err), "MAE_deg": err.abs().mean(), "max_abs_err_deg": err.abs().max(),
            "bias_deg": err.mean(), "err_sd_deg": err.std(ddof=1) if len(err) > 1 else np.nan}


BANDS = [("<20°", lambda m: m < 20), ("20–60°", lambda m: (m >= 20) & (m <= 60)), (">60°", lambda m: m > 60)]


def band_table(base, extra, angles=ANGLES):
    """Açı aralığına göre hata (sistem − manuel). Aralık, ÖLÇÜLEN (manuel) açının kendi değerine göre belirlenir
    (REBA gövde sınırları 20° ve 60°; diz/dirsek/üst kol için de aynı sınırlar uygulanır). Kümeler: temel (eşit aralıklı kareler),
    ek (yüksek açılı kareler; doluysa) ve birleşik."""
    sets = [("temel", base)]
    if extra is not None and any(extra[f"{a}_manual_deg"].notna().any() for a in angles):
        sets += [("ek", extra), ("birleşik", pd.concat([base, extra], ignore_index=True))]
    rows = []
    for a in angles:
        for set_name, d in sets:
            m, s = d[f"{a}_manual_deg"], d[f"{a}_sys_deg"]
            ok = m.notna() & s.notna()
            if not ok.any():
                continue
            for label, f in BANDS:
                sel = ok & f(m)
                stats = error_stats((s - m)[sel]) if sel.any() else {"n": 0, "MAE_deg": np.nan, "max_abs_err_deg": np.nan,
                                                                     "bias_deg": np.nan, "err_sd_deg": np.nan}
                rows.append({"angle": a, "band": label, "set": set_name, **stats})
    return pd.DataFrame(rows)


def save_worst_image(row, angle, rank, points, out_dir, img_dir=VAL_DIR):
    """Sol: sistemin iskeleti. Sağ: elle tıklanan noktalar (varsa). Yorum yok, yalnızca gösterim."""
    raw = cv2.imdecode(np.fromfile(str(img_dir / row.image), np.uint8), cv2.IMREAD_COLOR)
    lm_path = OUT / f"{row.video}_landmarks.csv"
    left = raw.copy()
    if lm_path.exists():
        lm = landmarks_array(pd.read_csv(lm_path))
        if int(row.frame_idx) < len(lm):
            draw_skeleton(left, lm[int(row.frame_idx)], row.side)
    right = raw.copy()
    for name, (x, y) in (points or {}).items():
        cv2.circle(right, (int(x), int(y)), 9, (0, 0, 255), -1, cv2.LINE_AA)
        cv2.putText(right, name[:2].upper(), (int(x) + 12, int(y) - 8), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 2, cv2.LINE_AA)
    scale = 0.5
    both = np.hstack([cv2.resize(p, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA) for p in (left, right)])
    head = np.full((70, both.shape[1], 3), 30, np.uint8)
    err = row.sys - row.man
    txt = f"{angle} | {row.video} kare {int(row.frame_idx)} | manuel {row.man:.1f} | sistem {row.sys:.1f} | hata {err:+.1f} deg"
    cv2.putText(head, txt, (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.putText(head, "sol: sistem iskeleti | sag: elle tiklanan noktalar", (10, 56), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (170, 170, 170), 1, cv2.LINE_AA)
    path = out_dir / f"{angle}_rank{rank}_{row.video}_f{int(row.frame_idx):05d}.png"
    imwrite(path, np.vstack([head, both]))
    return path


def extra_worst(extra, points):
    """Ek (yüksek açılı) kareler için hatası en büyük 3 gövde ve 3 diz karesi: extra/worst/*.png + validation_worst_frames_extra.csv.
    Mevcut (temel kare) çıktılarına dokunmaz."""
    out_dir = VAL_DIR / "extra" / "worst"
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []
    for a in ("trunk", "knee"):
        m, s = extra[f"{a}_manual_deg"], extra[f"{a}_sys_deg"]
        ok = m.notna() & s.notna()
        tmp = extra[ok].assign(man=m[ok], sys=s[ok])
        tmp["err"] = tmp["sys"] - tmp["man"]
        for rank, r in enumerate(tmp.reindex(tmp["err"].abs().sort_values(ascending=False).index).head(N_WORST).itertuples(), start=1):
            p = save_worst_image(r, a, rank, points.get(r.image, {}).get("points"), out_dir, img_dir=VAL_DIR / "extra")
            rows.append({"angle": a, "rank": rank, "video": r.video, "frame_idx": int(r.frame_idx), "group": r.group,
                         "manual_deg": r.man, "system_deg": r.sys, "error_deg": r.err, "image": str(p.relative_to(OUT))})
    pd.DataFrame(rows).to_csv(VAL_DIR / "validation_worst_frames_extra.csv", index=False, float_format="%.2f")
    print("\nEk karelerde en büyük hatalar (sistem − manuel):")
    print(pd.DataFrame(rows).round(1).to_string(index=False))


def upper_arm_validation(base, extra, pts_base, pts_extra):
    """Üst kol açısı (omuz–kalça–dirsek; angles.upper_arm_angle) doğrulaması. Referans değer, işaretleme aracının kaydettiği HAM
    tıklama koordinatlarından (annotation_points*.json: omuz, kalça, dirsek + bakış yönü) hesaplanır; yeni elle ölçüm gerekmez.
    Sistem değeri landmark CSV'sinden, açı hattıyla aynı temizlemeyle (visibility, interpolasyon, aynı hareketli ortalama penceresi) hesaplanır.
    Çıktılar: validation_upper_arm_frames.csv, validation_upper_arm_results.csv (mevcut dosyalara dokunmaz)."""
    cache, rows = {}, []
    for set_name, d, pts in (("temel", base, pts_base), ("ek", extra, pts_extra)):
        if d is None:
            continue
        for r in d.itertuples():
            e = pts.get(r.image)
            if not e or e.get("skipped_all") or not all(k in e.get("points", {}) for k in ("shoulder", "hip", "elbow")):
                continue
            p = {k: np.array([e["points"][k]], float) for k in ("shoulder", "hip", "elbow")}
            man = float(upper_arm_angle(p["shoulder"], p["hip"], p["elbow"], e["facing"])[0])
            if r.video not in cache:
                meta = json.loads((OUT / f"{r.video}_meta.json").read_text(encoding="utf-8"))
                win = json.loads((OUT / f"{r.video}_angle_stats.json").read_text(encoding="utf-8"))["_meta"]["smooth_window_frames"]
                cache[r.video] = upper_arm_series(pd.read_csv(OUT / f"{r.video}_landmarks.csv"), meta["side"], meta["facing_sign"], win)
            s = cache[r.video].iloc[int(r.frame_idx)]
            rows.append({"set": set_name, "video": r.video, "frame_idx": int(r.frame_idx), "upperarm_manual_deg": man,
                         "upperarm_sys_deg": s.upperarm_smooth, "upperarm_sys_raw_deg": s.upperarm_interp})
    if not rows:
        print("\nÜst kol açısı: işaretleme noktaları (omuz, kalça, dirsek) bulunamadı, doğrulama atlandı.")
        return
    fr = pd.DataFrame(rows)
    fr["error_deg"] = fr["upperarm_sys_deg"] - fr["upperarm_manual_deg"]
    fr.to_csv(VAL_DIR / "validation_upper_arm_frames.csv", index=False, float_format="%.2f")
    ok = fr.dropna(subset=["upperarm_sys_deg"])
    res = []
    for set_name, g in [("temel", ok[ok["set"] == "temel"]), ("ek", ok[ok["set"] == "ek"]), ("birleşik", ok)]:
        if len(g):
            res.append({"scope": "all", "band": "all", "set": set_name, **error_stats(g.error_deg)})
    for v, g in ok.groupby("video"):
        res.append({"scope": v, "band": "all", "set": "birleşik", **error_stats(g.error_deg)})
    bd = band_table(ok[ok["set"] == "temel"], ok[ok["set"] == "ek"] if (ok["set"] == "ek").any() else None, angles=["upperarm"])
    for r in bd.itertuples():
        res.append({"scope": "band", "band": r.band, "set": r.set, "n": r.n, "MAE_deg": r.MAE_deg, "max_abs_err_deg": r.max_abs_err_deg,
                    "bias_deg": r.bias_deg, "err_sd_deg": r.err_sd_deg})
    res = pd.DataFrame(res)
    res.to_csv(VAL_DIR / "validation_upper_arm_results.csv", index=False, float_format="%.3f")
    print("\nÜst kol açısı (omuz–kalça–dirsek; öne +, geriye −) — sistem − manuel:")
    print(res.round(2).to_string(index=False))


def main():
    path = VAL_DIR / "manual_angles.csv"
    if not path.exists():
        print("manual_angles.csv yok. Önce `python src/validation_prep.py` çalıştırılmalı.")
        return 1
    df = read_manual_csv(path)
    sidecar = VAL_DIR / "annotation_points.json"
    points1 = json.loads(sidecar.read_text(encoding="utf-8")).get("1", {}) if sidecar.exists() else {}
    rows, worst_rows = [], []
    out_dir = VAL_DIR / "worst"
    out_dir.mkdir(exist_ok=True)

    for a in ANGLES:
        m = df[f"{a}_manual_deg"]
        if m.notna().sum() == 0:
            print(f"UYARI: {a}_manual_deg sütunu boş, {LABELS[a]} atlandı.")
            continue
        if m.isna().any():
            print(f"UYARI: {a}_manual_deg içinde {int(m.isna().sum())} boş satır var, o satırlar atlandı.")
        print(f"{LABELS[a]}: {int((m.notna() & df[f'{a}_sys_deg'].notna()).sum())}/{len(df)} kare değerlendirildi.")
        for variant, col in (("yumuşatılmış", f"{a}_sys_deg"), ("tek-kare ham", f"{a}_sys_raw_deg")):
            ok = m.notna() & df[col].notna()
            rows.append({"angle": a, "system_series": variant, "scope": "all", **error_stats((df[col] - m)[ok])})
            if variant == "yumuşatılmış":      # video bazlı döküm
                for v, g in df[ok].groupby("video"):
                    rows.append({"angle": a, "system_series": variant, "scope": v, **error_stats(g[col] - g[f"{a}_manual_deg"])})

        # hatası en büyük kareler (yumuşatılmış sistem açısı)
        ok = m.notna() & df[f"{a}_sys_deg"].notna()
        tmp = df[ok].assign(man=m[ok], sys=df.loc[ok, f"{a}_sys_deg"])
        tmp["err"] = tmp["sys"] - tmp["man"]
        for rank, r in enumerate(tmp.reindex(tmp["err"].abs().sort_values(ascending=False).index).head(N_WORST).itertuples(), start=1):
            pts = points1.get(r.image, {}).get("points")
            p = save_worst_image(r, a, rank, pts, out_dir)
            worst_rows.append({"angle": a, "rank": rank, "video": r.video, "frame_idx": int(r.frame_idx), "manual_deg": r.man,
                               "system_deg": r.sys, "error_deg": r.err, "image": str(p.relative_to(OUT))})

        # 2. tur varsa: iki elle ölçüm arası fark (ölçüm tekrarlanabilirliği)
        c2 = f"{a}_manual2_deg"
        if c2 in df.columns and df[c2].notna().any():
            ok2 = m.notna() & df[c2].notna()
            rows.append({"angle": a, "system_series": "elle ölçüm tur2 − tur1", "scope": "repeatability",
                         **error_stats((df[c2] - m)[ok2])})

    if not rows:
        print("Doldurulmuş hiçbir manuel ölçüm yok; rapor üretilmedi. Şablondaki *_manual_deg sütunlarını doldurun.")
        return 1
    if not any(r["scope"] == "repeatability" for r in rows):
        print("Not: 2. tur (…_manual2_deg) boş/yok, ölçüm tekrarlanabilirliği hesaplanamadı.")
    res = pd.DataFrame(rows)
    res.to_csv(VAL_DIR / "validation_results.csv", index=False, float_format="%.3f")
    pd.DataFrame(worst_rows).to_csv(VAL_DIR / "validation_worst_frames.csv", index=False, float_format="%.2f")
    print(res.round(2).to_string(index=False))
    print("\nEn büyük hatalı kareler (sistem − manuel):")
    print(pd.DataFrame(worst_rows).round(1).to_string(index=False))

    # açı aralığına göre MAE (ek kareler doluysa onlar da dahil); yeni dosyaya yazılır, yukarıdaki sonuçlara dokunmaz
    extra_path = VAL_DIR / "manual_angles_extra.csv"
    extra = read_manual_csv(extra_path) if extra_path.exists() else None
    bands = band_table(df, extra)
    if extra is not None and not any(extra[f"{a}_manual_deg"].notna().any() for a in ANGLES):
        print("Not: manual_angles_extra.csv henüz doldurulmamış; açı aralığı tablosu yalnızca temel kareleri içerir.")
    bands.to_csv(VAL_DIR / "validation_band_results.csv", index=False, float_format="%.3f")
    print("\nAçı aralığına göre hata (aralık = manuel açı değeri; n = kare sayısı):")
    print(bands.round(2).to_string(index=False))
    side_json = VAL_DIR / "annotation_points_extra.json"
    pts_extra = json.loads(side_json.read_text(encoding="utf-8")).get("1", {}) if side_json.exists() else {}
    extra_filled = extra is not None and any(extra[f"{a}_manual_deg"].notna().any() for a in ANGLES)
    if extra_filled:
        extra_worst(extra, pts_extra)
    upper_arm_validation(df, extra if extra_filled else None, points1, pts_extra)

    fig, axes = plt.subplots(1, 3, figsize=(13, 4.4), facecolor=SURFACE)
    for ax, a in zip(axes, ANGLES):
        style(ax)
        ax.grid(axis="x", color="#e1e0d9", linewidth=0.8)
        ax.set_title(LABELS[a] + " (°)", loc="left", fontsize=10.5, color=INK)
        ok = df[f"{a}_manual_deg"].notna() & df[f"{a}_sys_deg"].notna()
        if not ok.any():
            ax.text(0.5, 0.5, "manuel ölçüm yok", transform=ax.transAxes, ha="center", color=MUTED)
            continue
        lo = float(min(df.loc[ok, f"{a}_manual_deg"].min(), df.loc[ok, f"{a}_sys_deg"].min())) - 5
        hi = float(max(df.loc[ok, f"{a}_manual_deg"].max(), df.loc[ok, f"{a}_sys_deg"].max())) + 5
        ax.plot([lo, hi], [lo, hi], color=MUTED, linewidth=1.2, label="y = x (mükemmel uyum)")
        if a == "trunk":     # ±10° hedef bandı
            ax.fill_between([lo, hi], [lo - 10, hi - 10], [lo + 10, hi + 10], color=MUTED, alpha=0.12, linewidth=0, label="±10°")
        for v, g in df[ok].groupby("video"):
            ax.scatter(g[f"{a}_manual_deg"], g[f"{a}_sys_deg"], s=36, color=VIDEO_COLORS.get(v, INK2),
                       edgecolor=SURFACE, linewidth=1, label=v, zorder=3)
        ax.set_xlim(lo, hi); ax.set_ylim(lo, hi); ax.set_aspect("equal", adjustable="box")
        r0 = res[(res.angle == a) & (res.scope == "all") & (res.system_series == "yumuşatılmış")].iloc[0]
        ax.text(0.97, 0.04, f"MAE = {r0.MAE_deg:.1f}°  bias = {r0.bias_deg:+.1f}°  n = {int(r0.n)}",
                transform=ax.transAxes, ha="right", fontsize=9, color=INK)
        ax.set_xlabel("elle ölçülen (°)", color=INK2)
        ax.set_ylabel("sistem (°)", color=INK2)
    axes[0].legend(frameon=False, fontsize=8.5, labelcolor=INK2, loc="upper left")
    fig.tight_layout()
    fig.savefig(VAL_DIR / "validation_scatter.png", dpi=150, facecolor=SURFACE)
    print(f"\nyazıldı: validation_results.csv, validation_worst_frames.csv, worst/*.png, validation_scatter.png ({VAL_DIR})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
