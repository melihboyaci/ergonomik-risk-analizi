"""
final_figures.py - Sunum için final grafikleri ve sayısal çıktılar (ön test dosyalarını yalnızca OKUR).

Çıktılar (outputs/final/):
  figures/reba_uyum.png         : 49 karede madde/toplam puan uyumu, kalibresiz ve kalibreli (reba_uyum.csv'den)
  figures/bant_suresi.png       : squat ve stoop'ta gövde REBA bantlarında geçen süre oranı
  figures/cevrim_tespiti.png    : squat ve stoop gövde eğrisi + önerilen çevrimler
  figures/sessiz_hata.png       : dayanıklılık: temiz ve şiddetli yağmurlu karede gövde açısı (tek kare, IMAGE modu)
  cevrimler.csv, bant_sureleri.csv, sessiz_hata.json

Kalibrasyon: standing videosunun ortalaması (rapordaki yöntem).
Kullanım:  python src/final_figures.py   (önce src/reba_eval.py çalıştırılmış olmalı)
"""
import json
import sys

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import analysis as an
from common import find_video, imwrite
from standard_time import band_time_share, detect_cycles, standard_time

FIG = an.FINAL / "figures"
ORANGE, BLUE, AQUA, GREY, INK = "#eb6834", "#2a78d6", "#1baf7a", "#898781", "#0b0b0b"


def style(ax):
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e1e0d9", lw=0.6)
    ax.set_axisbelow(True)


def load(name):
    lm, meta, _ = an.load_or_extract(find_video(name))
    return lm, meta, an.compute_series(lm, meta)


def fig_reba_agreement():
    ag = pd.read_csv(an.FINAL / "reba_uyum.csv", encoding="utf-8-sig")
    items = ["Gövde", "Üst kol", "Alt kol", "Toplam (diğerleri sabit)"]
    fig, ax = plt.subplots(figsize=(9, 4))
    w, x = 0.38, np.arange(len(items))
    for k, (variant, col) in enumerate([("kalibresiz", GREY), ("kalibreli", BLUE)]):
        d = ag[ag["sistem"] == variant].set_index("madde").loc[items]
        bars = ax.bar(x + (k - 0.5) * w, d["ayni_yuzde"], w, color=col, label=f"{variant}")
        for b, (n, same) in zip(bars, zip(d["n"], d["ayni"])):
            ax.text(b.get_x() + b.get_width() / 2, b.get_height() + 1.5, f"{same}/{n}", ha="center", fontsize=8.5,
                    color=INK)
    ax.set_xticks(x, ["Gövde", "Üst kol", "Alt kol", "Toplam*"])
    ax.set_ylim(0, 112)
    ax.set_ylabel("aynı puan çıkan kare (%)")
    ax.set_title("Program ile elle ölçümün REBA puanı uyumu (49 kare, kişi 1)", loc="left", fontsize=11)
    ax.legend(frameon=False, ncol=2, loc="lower right", bbox_to_anchor=(1.0, 1.0))
    style(ax)
    fig.text(0.01, 0.01, "* Toplam: boyun 1, bacak 1, bilek 1, yük 0, kavrama 0, aktivite 0 sabit; "
             "tüm maddelerde fark en çok ±1 puan.", fontsize=7.5, color=GREY)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(FIG / "reba_uyum.png", dpi=170)
    plt.close(fig)


def fig_bands_and_cycles(offset):
    band_rows, cyc_rows = [], []
    fig_c, axes_c = plt.subplots(2, 1, figsize=(10, 5.4), sharey=True)
    for ax, name in zip(axes_c, ["squat", "stoop"]):
        lm, meta, s = load(name)
        y = (s["trunk"] - offset).to_numpy()
        fps = meta["fps"]
        cyc = detect_cycles(y, fps)
        c, summ = standard_time(cyc, fps)
        c.insert(0, "video", name)
        cyc_rows.append(c)
        b = band_time_share(y, fps, s["upper_arm"].to_numpy())
        b.insert(0, "video", name)
        band_rows.append(b)
        t = s["t_sec"]
        ax.plot(t, y, color=ORANGE, lw=1.4)
        for r in cyc.itertuples():
            ax.axvspan(r.start_frame / fps, r.end_frame / fps, color=BLUE, alpha=0.13, lw=0)
            ax.text(r.peak_frame / fps, r.peak_deg + 4, str(r.cycle), ha="center", fontsize=8, color=BLUE)
        for lim in (20, 60):
            ax.axhline(lim, color=GREY, ls="--", lw=0.9)
        ax.axhspan(-5, 5, color=AQUA, alpha=0.10, lw=0)
        ax.set_title(f"{name}: {len(cyc)} çevrim önerildi, ortalama çevrim {summ['gz_mean_s']:.2f} s "
                     f"(eğik geçen {summ['egik_mean_s']:.2f} s)", loc="left",
                     fontsize=10)
        ax.set_ylabel("gövde (°)")
        style(ax)
    axes_c[-1].set_xlabel("zaman (s)")
    axes_c[0].set_ylim(-20, 120)
    fig_c.tight_layout()
    fig_c.savefig(FIG / "cevrim_tespiti.png", dpi=170)
    plt.close(fig_c)

    bands = pd.concat(band_rows, ignore_index=True)
    cycles = pd.concat(cyc_rows, ignore_index=True)
    fig, ax = plt.subplots(figsize=(9, 3.4))
    tb = bands[bands["aci"] == "Gövde"]
    colors = {1: AQUA, 2: "#9bc3ee", 3: BLUE, 4: ORANGE}
    for k, name in enumerate(["squat", "stoop"]):
        left = 0
        for r in tb[tb["video"] == name].itertuples():
            ax.barh(k, r.oran_yuzde, left=left, color=colors[r.puan], edgecolor="white",
                    label=f"{r.puan} · {r.bant}" if k == 0 else None)
            if r.oran_yuzde >= 6:
                ax.text(left + r.oran_yuzde / 2, k, f"%{r.oran_yuzde:.0f}", ha="center", va="center", fontsize=8.5,
                        color="white" if r.puan in (3, 4) else INK)
            left += r.oran_yuzde
    ax.set_yticks([0, 1], ["squat", "stoop"])
    ax.set_xlim(0, 100)
    ax.set_xlabel("videonun süresi içindeki oran (%)")
    ax.set_title("Gövdenin REBA puan bantlarında geçen süre (kalibre)", loc="left", fontsize=11)
    ax.legend(frameon=False, ncol=2, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.32))
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(FIG / "bant_suresi.png", dpi=170)
    plt.close(fig)
    return bands, cycles


def fig_silent_error(offset):
    """Squat'ın en riskli karelerinden biri: temiz ve şiddetli yağmur (seed 42) altında tek kare kestirim."""
    lm, meta, s = load("squat")
    path = find_video("squat")
    det = an.make_image_landmarker()
    best = None
    for i in an.risky_frames(s, offset, n=4):
        rgb = an.read_frame(path, i)[:, :, ::-1].copy()
        bad = an.degrade(rgb, rain="torrential")
        pc, pb = an.detect_image(det, rgb), an.detect_image(det, bad)
        ac, vc = an.trunk_from_points(pc, meta["side"], meta["facing_sign"])
        ab, vb = an.trunk_from_points(pb, meta["side"], meta["facing_sign"])
        res = {"kare": int(i), "temiz_aci": ac, "temiz_guven": vc, "bozuk_aci": ab, "bozuk_guven": vb,
               "fark": abs(ab - ac) if np.isfinite(ab) and np.isfinite(ac) else float("nan"),
               "sessiz_hata": bool(an.silent_error(ac, ab, vb))}
        if best is None or (res["sessiz_hata"], np.nan_to_num(res["fark"])) > (best[0]["sessiz_hata"],
                                                                               np.nan_to_num(best[0]["fark"])):
            best = (res, rgb, bad, pc, pb)
    res, rgb, bad, pc, pb = best
    panels = []
    for img, pts in ((rgb, pc), (bad, pb)):
        out = img[:, :, ::-1].copy()
        if pts is not None:
            an.blur_faces(out, pts)
            an.draw_skeleton(out, pts, meta["side"])
        panels.append(out[:, :, ::-1])
    fig, axes = plt.subplots(1, 2, figsize=(7.5, 6.6))
    titles = [f"Temiz: gövde {res['temiz_aci']:.1f}°, güven {res['temiz_guven']:.2f}",
              f"Şiddetli yağmur: gövde {res['bozuk_aci']:.1f}°, güven {res['bozuk_guven']:.2f}"]
    for ax, img, t in zip(axes, panels, titles):
        ax.imshow(img)
        ax.set_title(t, fontsize=9.5)
        ax.axis("off")
    verdict = (f"SESSİZ HATA: güven ≥ 0,8 ama açı {res['fark']:.1f}° farklı" if res["sessiz_hata"]
               else f"Fark {res['fark']:.1f}° (sessiz hata koşulu sağlanmadı)")
    fig.suptitle(f"squat, kare {res['kare']} · {verdict}", fontsize=11, color="#c0392b" if res["sessiz_hata"] else INK)
    fig.tight_layout()
    fig.savefig(FIG / "sessiz_hata.png", dpi=150)
    plt.close(fig)
    return res


def main():
    FIG.mkdir(parents=True, exist_ok=True)
    offset = float(load("standing")[2]["trunk"].mean())
    fig_reba_agreement()
    bands, cycles = fig_bands_and_cycles(offset)
    bands.to_csv(an.FINAL / "bant_sureleri.csv", index=False, encoding="utf-8-sig", float_format="%.3f")
    cycles.to_csv(an.FINAL / "cevrimler.csv", index=False, encoding="utf-8-sig", float_format="%.3f")
    se = fig_silent_error(offset)
    (an.FINAL / "sessiz_hata.json").write_text(json.dumps({**se, "kalibrasyon_ofseti": offset, "bozulma":
                                                           "RandomRain torrential, seed 42"}, indent=2,
                                                          ensure_ascii=False), encoding="utf-8")
    print("ofset", round(offset, 2))
    print(cycles.groupby("video")[["gz_s", "egik_s"]].agg(["count", "mean", "std"]).round(2))
    print(bands.round(1).to_string(index=False))
    print(se)
    return 0


if __name__ == "__main__":
    sys.exit(main())
