"""
degradation_test.py - Görüntü bozulmalarında sistemin ÇALIŞMA SINIRLARI (kırılma noktası) analizi.

Seçilen tek videoya (varsayılan squat) 6 bozulma türü, şiddet arttıkça uygulanır (albumentations):
  Gaussian blur, karartma (gamma), Gaussian gürültü, rastgele siyah blok kapanması (CoarseDropout),
  sis (RandomFog; 5 kademe + ayrı "uç durum"), yağmur (RandomRain).
Her varyant için landmark çıkarılır, açılar hesaplanır ve TEMİZ videonun açılarıyla kıyaslanır.

ÖNEMLİ: Buradaki sapma bir DOĞRULUK değil, TEMİZ VİDEOYA GÖRE TUTARLILIK ölçüsüdür. Temiz videodaki
tahminin kendisi de hatalı olabilir; gerçek doğruluk yalnızca elle ölçülen referansla (validation_*.py) ölçülür.

Ölçütler (tabloda):
  no_pose_pct     : landmark'ın HİÇ bulunamadığı karelerin yüzdesi (= landmark kaybı)
  trunk_valid_pct : gövde açısının geçerli (tüm noktalar visibility >= 0.5) olduğu karelerin yüzdesi
  mae_trunk/knee/elbow : bozulmuş ve temiz videonun HAM açıları arasındaki ortalama mutlak sapma (derece);
                  yalnızca iki videoda da geçerli ölçüm olan karelerde hesaplanır.
  side_same / facing_same : tahmin edilen taraf / bakış yönü temizdekiyle aynı mı (değilse sapma çok büyür)
  silent_hi_n     : SESSİZ HATA: sistem yüksek güven verdiği (gövde noktalarının min. visibility >= 0.8) halde
                  gövde açısı temizden > 10° sapan kare sayısı; silent_valid_n: aynısı, visibility >= 0.5 (geçerli sayılan) için.

KIRILMA NOKTASI = o türde şiddet arttıkça ilk kez (gövde MAE > 10°) VEYA (landmark kaybı > %20) olan seviye.
"Uç durum" seviyeleri (kişiyi tamamen kapatan sis) bu aramaya katılmaz, ayrıca etiketlenir ve ayrıca raporlanır.
Bozulmalar kare başına rastgeledir (tohum sabit: 42), yani her çalıştırmada aynı sonuç çıkar.

Çıktılar (outputs/degradation/): degradation_table.csv, breakpoints.csv, degradation_plot.png, degradation_examples.png,
  silent_error_example.png (varsa), degradation_meta.json

Kullanım:  python src/degradation_test.py [--video squat] [--max-side 960] [--smooth 5] [--stride 2] [--max-seconds 14]
(--stride ve --max-seconds yalnızca hız içindir; temiz ve bozulmuş varyantlara aynı şekilde uygulanır.)
"""
import argparse
import json
import sys
import time
from pathlib import Path

import albumentations as A
import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from angles import compute_angles
from common import ANGLES, OUT, find_video, imwrite
from plot_angles import BASE, INK, INK2, MUTED, SURFACE, style
from pose_extract import analyze_pose, detect_video, draw_skeleton, landmarks_array

SEED = 42
DEG_DIR = OUT / "degradation"
# Eşikler. Kırılma eşiği kullanıcının önerisidir; HI_VIS (yüksek güven) benim seçimimdir.
BREAK_TRUNK_DEG = 10.0     # gövde sapması (MAE) bunu aşarsa güvenilmez
BREAK_LOSS_PCT = 20.0      # landmark kaybı bunu aşarsa güvenilmez
SILENT_DEV_DEG = 10.0      # sessiz hata: tek karede gövde sapması
HI_VIS = 0.8               # "yüksek güven" = gövde noktalarının min. visibility'si
# Kategorik palet sırası (mavi, turuncu, aqua, sarı, macenta, yeşil)
TYPE_COLORS = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300"]


def build_variants():
    """bozulma türü -> [(şiddet açıklaması, albumentations dönüşümü, uç_durum_mu)] (şiddet artan sırada).
    Parametre anlamları kurulu sürümün (albumentations 2.x) imzasından doğrulandı:
      GaussianBlur  sigma_limit: piksel; çekirdek boyu sigma'dan otomatik (blur_limit=0)
      RandomGamma   gamma_limit: yüzde (200 -> gamma 2.0; >1 daha karanlık)
      GaussNoise    std_range: 255'e oranla gürültü standart sapması
      CoarseDropout num_holes_range, hole_*_range: float ise görüntü boyutuna oran; fill=0 siyah
      RandomFog     fog_coef_range: yoğunluk, alpha_coef: sis dairelerinin saydamlığı
      RandomRain    rain_type: drizzle < heavy < torrential
    Sis kademeleri gözle kalibre edildi (kişinin seçilebildiği aralık); son satır kişiyi tamamen kapatan uç durumdur."""
    fog = [(f"fog={c}, alpha={a}", A.RandomFog(fog_coef_range=(c, c), alpha_coef=a, p=1.0), False)
           for c, a in ((0.3, 0.08), (0.4, 0.10), (0.5, 0.12), (0.6, 0.16), (0.65, 0.20))]
    fog.append(("fog=1.0, alpha=0.4 (uç durum)", A.RandomFog(fog_coef_range=(1.0, 1.0), alpha_coef=0.4, p=1.0), True))
    return {
        "Gaussian blur": [(f"sigma={s}", A.GaussianBlur(sigma_limit=(s, s), p=1.0), False) for s in (2, 5, 10)],
        "Karartma (gamma)": [(f"gamma={g / 100:g}", A.RandomGamma(gamma_limit=(g, g), p=1.0), False) for g in (200, 350, 500)],
        "Gaussian gürültü": [(f"std={s}", A.GaussNoise(std_range=(s, s), mean_range=(0, 0), p=1.0), False)
                             for s in (0.05, 0.15, 0.30)],
        "Siyah blok": [(f"{n} blok, kenar %{round(h * 100)}",
                        A.CoarseDropout(num_holes_range=(n, n), hole_height_range=(h, h),
                                        hole_width_range=(h, h), fill=0, p=1.0), False)
                       for n, h in ((2, 0.10), (4, 0.15), (6, 0.20))],
        "Sis": fog,
        "Yağmur": [(t, A.RandomRain(rain_type=t, p=1.0), False) for t in ("drizzle", "heavy", "torrential")],
    }


def run(video, max_side, smooth, effect=None, keep=(), **sub):
    """Bir varyantı (bozulmuş ya da temiz) baştan sona işler."""
    transform = None
    if effect is not None:
        comp = A.Compose([effect], seed=SEED)
        transform = lambda rgb: comp(image=rgb)["image"]
    df, info = detect_video(video, max_side=max_side, transform=transform, snapshot_frac=0.5, keep_frames=set(keep), **sub)
    meta = analyze_pose(df)
    ang, _ = compute_angles(df, meta["side"], meta["facing_sign"], smooth)
    return df, ang, meta, info


def trunk_vis(df, side):
    """Kare başına gövde noktalarının (omuz, kalça) en düşük visibility'si; landmark yoksa NaN."""
    return np.fmin(df[f"{side}_shoulder_vis"], df[f"{side}_hip_vis"]).to_numpy()


def compare(clean_ang, clean_meta, df, ang, meta):
    """Bozulmuş videonun ölçütleri (temiz videoya göre). Döner: (ölçüt sözlüğü, kare başına gövde sapması, min visibility)."""
    n = min(len(clean_ang), len(ang))
    row = {"no_pose_pct": 100 * (1 - df["detected"].mean()),
           "trunk_valid_pct": 100 * ang["trunk_raw"].notna().mean(),
           "side_same": meta["side"] == clean_meta["side"], "facing_same": meta["facing"] == clean_meta["facing"]}
    dev_trunk = np.full(n, np.nan)
    for a in ANGLES:
        c, d = clean_ang[f"{a}_raw"][:n], ang[f"{a}_raw"][:n]
        dev = (c - d).abs().to_numpy()                       # iki videoda da geçerli değilse NaN
        row[f"mae_{a}"] = float(np.nanmean(dev)) if np.isfinite(dev).any() else np.nan
        if a == "trunk":
            dev_trunk = dev
    vis = trunk_vis(df, meta["side"])[:n]
    row["max_dev_trunk"] = float(np.nanmax(dev_trunk)) if np.isfinite(dev_trunk).any() else np.nan
    row["silent_hi_n"] = int(np.sum((vis >= HI_VIS) & (dev_trunk > SILENT_DEV_DEG)))
    row["silent_valid_n"] = int(np.sum((vis >= 0.5) & (dev_trunk > SILENT_DEV_DEG)))
    row["compared_n"] = int(np.isfinite(dev_trunk).sum())
    return row, dev_trunk, vis


def snapshot_with_skeleton(df, info, meta):
    """Ortadaki bozulmuş kare (varsa iskeletle) -> RGB."""
    img, i = info["snapshot"], info["snapshot_idx"]
    if img is None:
        return None
    bgr = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)
    if df["detected"].iloc[i]:
        draw_skeleton(bgr, landmarks_array(df)[i], meta["side"])
    return cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)


def find_breakpoints(table):
    """Her tür için ilk kırılma seviyesi (uç durumlar hariç) ve uç durum sonucu."""
    rows = []
    for kind, g in table[table["type"] != "Temiz"].groupby("type", sort=False):
        normal, extreme = g[~g["extreme"]], g[g["extreme"]]
        broke = normal[(normal["mae_trunk"] > BREAK_TRUNK_DEG) | (normal["no_pose_pct"] > BREAK_LOSS_PCT) | normal["mae_trunk"].isna()]
        entry = {"type": kind, "levels_tested": len(normal), "breakpoint_level": np.nan, "breakpoint_param": "kırılmadı (denenen aralıkta)",
                 "reason": "", "extreme_param": "", "extreme_breaks": ""}
        if len(broke):
            r = broke.iloc[0]
            why = []
            if r.mae_trunk > BREAK_TRUNK_DEG:
                why.append(f"gövde sapması {r.mae_trunk:.1f}° > {BREAK_TRUNK_DEG:.0f}°")
            if r.no_pose_pct > BREAK_LOSS_PCT:
                why.append(f"landmark kaybı %{r.no_pose_pct:.0f} > %{BREAK_LOSS_PCT:.0f}")
            entry.update(breakpoint_level=int(r.level), breakpoint_param=r.param, reason="; ".join(why))
        if len(extreme):
            e = extreme.iloc[0]
            entry.update(extreme_param=e.param, extreme_breaks=bool((e.mae_trunk > BREAK_TRUNK_DEG) or (e.no_pose_pct > BREAK_LOSS_PCT)
                                                                     or np.isnan(e.mae_trunk)))
        rows.append(entry)
    return pd.DataFrame(rows)


def plot_examples(snaps, size):
    """Satır = bozulma türü, sütun = temiz + seviyeler (sis için 5 kademe + uç durum)."""
    kinds = list(snaps)
    ncol = max(len(v) for v in snaps.values())
    aspect = size[0] / size[1]
    ch = 2.2
    fig, axes = plt.subplots(len(kinds), ncol, figsize=(ncol * ch * aspect + 1.2, len(kinds) * ch + 0.6),
                             facecolor=SURFACE, squeeze=False)
    for r, kind in enumerate(kinds):
        for c in range(ncol):
            ax = axes[r][c]
            ax.axis("off")
            if c >= len(snaps[kind]):
                continue
            img, title = snaps[kind][c]
            if img is not None:
                ax.imshow(img)
            if r == 0 or c > 0:
                ax.set_title(title if c == 0 else f"seviye {c}\n{title}", fontsize=6.5, color=INK2)
        axes[r][0].text(-0.04, 0.5, kind, transform=axes[r][0].transAxes, rotation=90, va="center",
                        ha="right", fontsize=9, color=INK)
    fig.tight_layout()
    fig.savefig(DEG_DIR / "degradation_examples.png", dpi=130, facecolor=SURFACE)
    plt.close(fig)


def plot_table(table, bps, video_name):
    """(a) gövde sapması ve (b) landmark kaybı - şiddet seviyesine göre; eşik çizgileri ve kırılma noktaları."""
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5), facecolor=SURFACE)
    panels = [("mae_trunk", "(a) Gövde açısı sapması, MAE (°)", BREAK_TRUNK_DEG),
              ("no_pose_pct", "(b) Landmark kaybı (% kare)", BREAK_LOSS_PCT)]
    kinds = [k for k in table["type"].unique() if k != "Temiz"]
    for ax, (col, title, thr) in zip(axes, panels):
        style(ax)
        ax.set_title(title, loc="left", fontsize=10.5, color=INK)
        ax.axhline(thr, color=MUTED, linestyle=(0, (4, 3)), linewidth=1.2, zorder=1)
        ax.annotate(f"eşik: {thr:g}", (0.0, thr), xycoords=("axes fraction", "data"), xytext=(4, 3), textcoords="offset points",
                    fontsize=8.5, color=INK2)
        for color, kind in zip(TYPE_COLORS, kinds):
            sub = table[table["type"] == kind]
            norm, ext = sub[~sub["extreme"]], sub[sub["extreme"]]
            ax.plot(norm["level"], norm[col], color=color, linewidth=2, marker="o", markersize=6,
                    markeredgecolor=SURFACE, markeredgewidth=1.5, label=kind)
            if len(ext):         # uç durum: boş marker, noktalı bağlantı
                ax.plot([norm["level"].iloc[-1], ext["level"].iloc[0]], [norm[col].iloc[-1], ext[col].iloc[0]],
                        color=color, linewidth=1.2, linestyle=":")
                ax.plot(ext["level"], ext[col], color=color, marker="o", markersize=8, markerfacecolor=SURFACE, markeredgewidth=2, linestyle="")
            bp = bps[bps["type"] == kind].iloc[0]
            if not np.isnan(bp.breakpoint_level):      # kırılma noktası: halka (yalnızca eşiği bu panelde aşan ölçütte)
                v = norm[norm["level"] == bp.breakpoint_level][col].iloc[0]
                if not v > thr:
                    continue
                ax.plot([bp.breakpoint_level], [v], marker="o", markersize=13, markerfacecolor="none", markeredgecolor=INK, markeredgewidth=1.6, linestyle="")
        top = table[col].replace([np.inf], np.nan).max()
        top = max(top * 1.08 if np.isfinite(top) else thr * 2, thr * 1.6)
        ax.set_ylim(-0.04 * top, top)         # 0 değerindeki işaretler kırpılmasın
        if col == "no_pose_pct":
            ax.set_ylim(-4, 100)
        nmax = int(table["level"].max())
        ax.set_xticks(range(1, nmax + 1), [str(i) if i < nmax or not table[table["level"] == nmax]["extreme"].any() else "uç" for i in range(1, nmax + 1)])
        ax.set_xlabel("şiddet seviyesi (her türde 1 = en hafif; 'uç' = kişiyi tamamen kapatan sis)", color=INK2, fontsize=9)
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="lower center", ncol=len(labels), frameon=False, fontsize=9, labelcolor=INK2)
    fig.suptitle(f"Bozulma şiddeti arttıkça sistemin çalışma sınırları ({video_name}). Halka = kırılma noktası. "
                 f"Not: temiz videoya göre TUTARLILIK, doğruluk değil.", x=0.01, ha="left", fontsize=10.5, color=INK)
    fig.tight_layout(rect=(0, 0.06, 1, 0.95))
    fig.savefig(DEG_DIR / "degradation_plot.png", dpi=150, facecolor=SURFACE)
    plt.close(fig)


def save_silent_example(video, max_side, smooth, sub, best, meta0):
    """En kötü sessiz-hata karesini yeniden üretir (aynı tohum -> aynı bozulmuş kare) ve temizle yan yana kaydeder."""
    kind, level, idx = best["type"], best["level"], best["idx"]
    effect = [e for (_, e, _) in build_variants()[kind]][level - 1]            # taze (aynı parametreli) dönüşüm nesnesi
    dfd, angd, metad, infod = run(video, max_side, smooth, effect, keep={idx}, **sub)
    dfc, angc, metac, infoc = run(video, max_side, smooth, None, keep={idx}, **sub)
    dev = abs(angc["trunk_raw"][idx] - angd["trunk_raw"][idx])
    vis = trunk_vis(dfd, metad["side"])[idx]
    panels = []
    for df, meta, info in ((dfc, metac, infoc), (dfd, metad, infod)):
        bgr = cv2.cvtColor(info["kept"][idx], cv2.COLOR_RGB2BGR)
        if df["detected"].iloc[idx]:
            draw_skeleton(bgr, landmarks_array(df)[idx], meta["side"])
        panels.append(bgr)
    both = np.hstack(panels)
    head = np.full((72, both.shape[1], 3), 30, np.uint8)
    cv2.putText(head, f"sessiz hata | {kind} / {best['param']} | islenen kare {idx}", (10, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.putText(head, f"sol: temiz (govde {angc['trunk_raw'][idx]:.1f} deg) | sag: bozulmus (govde {angd['trunk_raw'][idx]:.1f} deg, min visibility {vis:.2f}) | sapma {dev:.1f} deg",
                (10, 58), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (170, 170, 170), 1, cv2.LINE_AA)
    imwrite(DEG_DIR / "silent_error_example.png", np.vstack([head, both]))
    # yeniden üretimin aynı sonucu verdiğini doğrula (determinizm kontrolü)
    return float(dev), float(vis)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", default="squat", help="video adı (videos/ içinde) veya dosya yolu")
    ap.add_argument("--max-side", type=int, default=960, help="kareler uzun kenarı bu değere küçültülür (hız); 0 = küçültme")
    ap.add_argument("--smooth", type=int, default=5)
    ap.add_argument("--stride", type=int, default=1, help="her N. kareyi işle (60 fps video için 2 -> 30 fps gibi); hız için")
    ap.add_argument("--max-seconds", type=float, default=None, help="videonun yalnızca ilk N saniyesini işle; hız için")
    args = ap.parse_args(argv)
    video = Path(args.video) if Path(args.video).exists() else find_video(args.video)
    if video is None:
        print(f"Video bulunamadı: {args.video} (videos/ içine koyun).")
        return 1
    max_side = args.max_side or None
    sub = dict(stride=args.stride, max_seconds=args.max_seconds)
    DEG_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    print(f"Temiz referans işleniyor: {video.name}")
    df0, ang0, meta0, info0 = run(video, max_side, args.smooth, **sub)
    if not meta0["reliable"] or ang0["trunk_raw"].notna().sum() == 0:
        print("Temiz videoda landmark/geçerli gövde açısı yok; bozulma testi anlamsız. Durduruldu.")
        return 1
    rows = [{"type": "Temiz", "level": 0, "param": "-", "extreme": False, **compare(ang0, meta0, df0, ang0, meta0)[0]}]
    rows[0].update({f"mae_{a}": np.nan for a in ANGLES})       # temiz-temiz kıyas anlamsız
    clean_snap = (snapshot_with_skeleton(df0, info0, meta0), "temiz")
    snaps, best = {}, None

    for kind, levels in build_variants().items():
        snaps[kind] = [clean_snap]
        for lvl, (param, effect, extreme) in enumerate(levels, start=1):
            df, ang, meta, info = run(video, max_side, args.smooth, effect, **sub)
            m, dev, vis = compare(ang0, meta0, df, ang, meta)
            rows.append({"type": kind, "level": lvl, "param": param, "extreme": extreme, **m})
            snaps[kind].append((snapshot_with_skeleton(df, info, meta), param))
            # en kötü SESSİZ HATA karesi (önce yüksek güvenli kareler; yoksa geçerli sayılan kareler)
            for floor in (HI_VIS, 0.5):
                cand = np.where((vis >= floor) & (dev > SILENT_DEV_DEG), dev, -1.0)
                if cand.max() > 0:
                    if best is None or floor > best["floor"] or (floor == best["floor"] and cand.max() > best["dev"]):
                        best = {"type": kind, "level": lvl, "param": param, "idx": int(cand.argmax()), "dev": float(cand.max()), "floor": floor}
                    break
            print(f"  {kind:17s} sev.{lvl}{' (uç)' if extreme else '     '} {param:30s} kayıp %{m['no_pose_pct']:5.1f} | "
                  f"MAE gövde {m['mae_trunk']:5.1f}° diz {m['mae_knee']:5.1f}° dirsek {m['mae_elbow']:5.1f}° | "
                  f"sessiz hata (vis>=0.8): {m['silent_hi_n']} / (>=0.5): {m['silent_valid_n']} kare"
                  f"{'' if m['side_same'] and m['facing_same'] else '  <-- taraf/yön değişti!'}")

    table = pd.DataFrame(rows)
    bps = find_breakpoints(table)
    table.to_csv(DEG_DIR / "degradation_table.csv", index=False, float_format="%.2f", encoding="utf-8-sig")
    bps.to_csv(DEG_DIR / "breakpoints.csv", index=False, float_format="%.2f", encoding="utf-8-sig")
    plot_table(table, bps, video.stem)
    plot_examples(snaps, (info0["width"], info0["height"]))
    meta = {"video": video.name, "max_side": max_side, "smooth": args.smooth, "stride": args.stride, "max_seconds": args.max_seconds,
            "frames_processed": int(len(df0)), "effective_fps": info0["fps"], "seed": SEED,
            "break_trunk_deg": BREAK_TRUNK_DEG, "break_loss_pct": BREAK_LOSS_PCT, "silent_dev_deg": SILENT_DEV_DEG, "hi_vis": HI_VIS,
            "silent_example": None}
    print("\nKırılma noktaları (gövde MAE > %g° veya kayıp > %%%g):" % (BREAK_TRUNK_DEG, BREAK_LOSS_PCT))
    print(bps[["type", "breakpoint_param", "reason", "extreme_param", "extreme_breaks"]].to_string(index=False))
    if best is not None:
        print(f"\nSessiz hata örneği kaydediliyor: {best['type']} / {best['param']} / kare {best['idx']} (sapma {best['dev']:.1f}°, "
              f"eşik visibility >= {best['floor']})")
        dev_re, vis_re = save_silent_example(video, max_side, args.smooth, sub, best, meta0)
        meta["silent_example"] = {**best, "reproduced_dev": dev_re, "reproduced_vis": vis_re}
        if abs(dev_re - best["dev"]) > 0.05:
            print(f"UYARI: yeniden üretilen sapma ({dev_re:.2f}°) ilk koşudakinden ({best['dev']:.2f}°) farklı; örnek görsel birebir aynı kare olmayabilir.")
    else:
        print("\nSessiz hata bulunamadı: visibility >= 0.5 olup temizden >10° sapan hiçbir kare yok.")
    (DEG_DIR / "degradation_meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"\nTamamlandı ({time.time() - t0:.0f} s). Çıktılar: {DEG_DIR}")
    print("Hatırlatma: sapma = temiz videoya göre tutarlılık; gerçek doğruluk değil.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
