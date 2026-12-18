"""
plot_angles.py - Açı zaman grafikleri.

Çıktılar (outputs/):
  <ad>_angles.png          : o videonun gövde / diz / dirsek açısı (ham + yumuşatılmış), zaman = saniye
  squat_vs_stoop_trunk.png : squat ve stoop gövde eğimi eğrileri TEK grafikte (ayrışma testinin ana görseli)
Gövde grafiklerinde REBA gövde sınırları (20° ve 60°) yatay referans çizgisi olarak gösterilir.

Kullanım:  python src/plot_angles.py
"""
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from common import ANGLES, OUT, VIDEO_NAMES

# Renkler: dataviz paleti (açık yüzey). Kategorik sıra: mavi, turuncu, aqua.
INK, INK2, MUTED, GRID, BASE, SURFACE = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#fcfcfb"
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
VIDEO_COLORS = {"standing": AQUA, "squat": ORANGE, "stoop": BLUE}
TITLES = {"trunk": "Gövde eğimi (°)  [öne +, geriye −]", "knee": "Diz bükülmesi (°)", "elbow": "Dirsek bükülmesi (°)"}
REBA_TRUNK = (20, 60)


def style(ax):
    """Sade eksen: ince ızgara, üst/sağ çerçeve yok, ikincil mürekkep rengi."""
    ax.set_facecolor(SURFACE)
    ax.grid(axis="y", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(BASE)
    ax.tick_params(colors=INK2, labelsize=9)


def reba_lines(ax):
    for v in REBA_TRUNK:
        ax.axhline(v, color=MUTED, linestyle=(0, (4, 3)), linewidth=1.2, zorder=1)
        ax.annotate(f"REBA {v}°", (1.0, v), xycoords=("axes fraction", "data"), xytext=(-4, 3),
                    textcoords="offset points", ha="right", va="bottom", fontsize=8.5, color=INK2)


def load(name):
    p = OUT / f"{name}_angles.csv"
    return pd.read_csv(p) if p.exists() else None


def plot_one(name, df):
    fig, axes = plt.subplots(3, 1, figsize=(9, 8), sharex=True, facecolor=SURFACE)
    for ax, a in zip(axes, ANGLES):
        style(ax)
        ax.plot(df.t_sec, df[f"{a}_raw"], color=MUTED, linewidth=1, alpha=0.9, label="ham (geçerli ölçümler)")
        filled = df[df[f"{a}_filled"]]
        ax.scatter(filled.t_sec, filled[f"{a}_interp"], s=14, color=ORANGE, zorder=3, label="interpolasyonla doldurulan kare")
        ax.plot(df.t_sec, df[f"{a}_smooth"], color=BLUE, linewidth=2, label="yumuşatılmış (hareketli ort.)")
        ax.set_title(TITLES[a], loc="left", fontsize=10.5, color=INK)
        if a == "trunk":
            reba_lines(ax)
    axes[0].legend(frameon=False, fontsize=8.5, labelcolor=INK2, loc="upper left", ncol=3)
    axes[-1].set_xlabel("zaman (s)", color=INK2)
    fig.suptitle(f"{name}: 2D açılar (tek kamera, yandan görünüm)", x=0.01, ha="left", fontsize=12, color=INK)
    fig.tight_layout()
    fig.savefig(OUT / f"{name}_angles.png", dpi=150, facecolor=SURFACE)
    plt.close(fig)


def plot_squat_vs_stoop(sq, st):
    if sq.trunk_smooth.notna().sum() == 0 or st.trunk_smooth.notna().sum() == 0:
        print("squat/stoop için geçerli gövde açısı yok (landmark bulunamamış); karşılaştırma grafiği üretilmedi.")
        return False
    fig, ax = plt.subplots(figsize=(9, 5), facecolor=SURFACE)
    style(ax)
    for name, df in (("squat", sq), ("stoop", st)):
        c = VIDEO_COLORS[name]
        ax.plot(df.t_sec, df.trunk_raw, color=c, linewidth=1, alpha=0.35)
        mx = df.trunk_smooth.max()
        ax.plot(df.t_sec, df.trunk_smooth, color=c, linewidth=2.2, label=f"{name} (maks {mx:.0f}°)")
        i = df.trunk_smooth.idxmax()
        ax.annotate(f"{name}: {mx:.0f}°", (df.t_sec[i], mx), xytext=(6, 6), textcoords="offset points",
                    fontsize=9, color=INK)
    reba_lines(ax)
    ax.margins(y=0.1)       # tepe etiketleri kırpılmasın
    ax.set_xlabel("zaman (s)", color=INK2)
    ax.set_ylabel("gövde eğimi (°)  [öne +]", color=INK2)
    ax.legend(frameon=False, fontsize=9.5, labelcolor=INK2, loc="lower right", ncol=2, bbox_to_anchor=(1, 1.01))
    ax.set_title("Squat ve stoop gövde eğimi eğrileri (ince çizgi: ham, kalın: yumuşatılmış)",
                 loc="left", fontsize=11, color=INK, pad=22)
    fig.tight_layout()
    fig.savefig(OUT / "squat_vs_stoop_trunk.png", dpi=150, facecolor=SURFACE)
    plt.close(fig)
    return True


def main():
    data = {n: load(n) for n in VIDEO_NAMES}
    if all(v is None for v in data.values()):
        print("Açı dosyası yok. Önce pose_extract.py ve angles.py çalıştırılmalı.")
        return 1
    for n, df in data.items():
        if df is None:
            print(f"{n}: açı dosyası yok, atlandı.")
        else:
            plot_one(n, df)
            print(f"yazıldı: outputs/{n}_angles.png")
    if data["squat"] is not None and data["stoop"] is not None:
        if plot_squat_vs_stoop(data["squat"], data["stoop"]):
            print("yazıldı: outputs/squat_vs_stoop_trunk.png")
    else:
        print("squat ve stoop birlikte olmadığı için karşılaştırma grafiği üretilmedi.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
