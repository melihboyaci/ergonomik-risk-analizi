"""
validation_prep.py - Elle ölçüm (Kinovea / açıölçer / manual_annotate.py) için doğrulama karelerini hazırlar.

TEMEL GRUP (varsayılan): her videodan EŞİT ARALIKLI 10 kare (videoyu 10 eşit dilime böler, her dilimin ortasındaki
kareyi alır; böylece ilk/son karenin geçiş bulanıklığından kaçınılır).
Çıktılar (outputs/validation/):
  <ad>_f<kare>.png            : ham kare (elle ölçeceğiniz görüntü)
  overlay/<ad>_f<kare>.png    : aynı kare + sistemin iskeleti ve açıları (yalnızca kontrol için bakın,
                                ölçüm yaparken ham kareyi kullanın ki sistem sonucundan etkilenmeyin)
  manual_angles.csv           : doldurulacak şablon. *_manual_deg sütunlarını SİZ doldurursunuz.

EK GRUP (--extra): temel grupta dinlenme anları ağırlıkta kaldığı için YÜKSEK AÇILI karelerden ek doğrulama kareleri.
Her videoda yumuşatılmış gövde eğimine göre (gövde eğimi hiç 20°'ye ulaşmayan videolar, ör. standing, atlanır):
  zirve (peak)  : gövde eğiminin en yüksek olduğu ~5 kare; birbirinden en az 1 s uzak (farklı tekrarlardan başlayarak)
  mid20_60      : 20-60° aralığından ~5 kare; bu aralığın açı dağılımını (alt-üst uç dahil) kapsayacak şekilde, birbirinden
                  ve zirve karelerinden en az 1 s uzak
Temel gruptaki kareler (±0,25 s) hariç tutulur. Çıktılar (temel gruba DOKUNMAZ):
  outputs/validation/extra/<ad>_f<kare>.png, extra/overlay/…, outputs/validation/manual_angles_extra.csv ('group' sütunu ek)
  İşaretlemek için: python src/manual_annotate.py --group extra

Elle ölçüm tanımları (sistemle AYNI olmalı), tablodaki 'side' sütunundaki vücut yarısında:
  trunk_manual_deg : kalça→omuz doğrusunun düşeyle (dikey) açısı. Dik = 0°, öne eğilme +, geriye eğilme −.
  knee_manual_deg  : 180° − (kalça-diz-ayak bileği iç açısı). Bacak düz = 0°.
  elbow_manual_deg : 180° − (omuz-dirsek-bilek iç açısı). Kol düz = 0°.
Not: 'facing' sütunu kişinin baktığı yönü gösterir (right = görüntüde sağa bakıyor).

Kullanım:  python src/validation_prep.py [--force]            (temel grup)
           python src/validation_prep.py --extra [--force]    (ek grup)
"""
import argparse
import json
import shutil
import sys

import cv2
import numpy as np
import pandas as pd

from common import ANGLES, OUT, VIDEO_NAMES, find_video, imwrite, read_manual_csv
from pose_extract import draw_skeleton, landmarks_array

N_FRAMES = 10
VAL_DIR = OUT / "validation"
EXTRA_DIR = VAL_DIR / "extra"
EXTRA_PER_GROUP = 5
MIN_SEP_S = 1.0        # ek kareler arası en az süre (s)
EXCL_S = 0.25          # temel gruptaki karelere en fazla bu kadar yakın olamaz (s)


def pick_frames(n, k=N_FRAMES):
    """n kareyi k eşit dilime böl, her dilimin ortasını al."""
    return np.unique(((np.arange(k) + 0.5) * n / k).astype(int))


def pick_extra(trunk, fps, existing, k=EXTRA_PER_GROUP):
    """Yüksek açılı ek kareler. trunk: yumuşatılmış gövde eğimi (kare başına), existing: temel grup kare indeksleri.
    Döner: [(kare, grup_adı), ...]; zirve kareleri önce."""
    sep, excl = int(MIN_SEP_S * fps), int(EXCL_S * fps)
    t = np.asarray(trunk, float)
    blocked = np.zeros(len(t), bool)
    for e in existing:
        blocked[max(0, e - excl): e + excl + 1] = True
    picked = []

    def ok(i):
        return not blocked[i] and np.isfinite(t[i]) and all(abs(i - j) >= sep for j, _ in picked)

    for i in np.argsort(-np.nan_to_num(t, nan=-1e9)):          # zirve: en yüksek, birbirinden uzak
        if len([1 for _, g in picked if g == "peak"]) >= k:
            break
        if ok(i):
            picked.append((int(i), "peak"))
    cand = np.where((t >= 20) & (t <= 60))[0]                  # 20-60° aralığı: açı dağılımını kapsa
    if len(cand):
        targets = np.linspace(np.percentile(t[cand], 5), np.percentile(t[cand], 95), k)
        for tg in targets:
            for i in cand[np.argsort(np.abs(t[cand] - tg))]:   # hedef açıya en yakın, uygun kare
                if ok(i):
                    picked.append((int(i), "mid20_60"))
                    break
    return picked


def pick_pexels(trunk, knee, fps, k=(4, 5, 5)):
    """İkinci kişi (Pexels squat) için kareler: dik duruş, orta eğim (15-35°) ve gövde zirvesi; birbirinden ≥ 0,25 s uzak (video yalnızca ~6 s).
    Dik duruş = sistemin diz bükülmesi < 10° ve gövdesi |açı| < 15° olan kareler (kalibrasyon testi için)."""
    sep = int(0.25 * fps)
    t, kn = np.asarray(trunk, float), np.asarray(knee, float)
    picked = []

    def ok(i):
        return np.isfinite(t[i]) and all(abs(i - j) >= sep for j, _ in picked)

    for i in np.argsort(-np.nan_to_num(t, nan=-1e9)):                    # zirve
        if sum(g == "peak" for _, g in picked) >= k[2]:
            break
        if ok(i):
            picked.append((int(i), "peak"))
    for name, cand in (("upright", np.where((kn < 10) & (np.abs(t) < 15))[0]), ("mid15_35", np.where((t >= 15) & (t <= 35))[0])):
        n = k[0] if name == "upright" else k[1]
        if not len(cand):
            continue
        targets = cand[np.linspace(0, len(cand) - 1, n).astype(int)] if name == "upright" else None   # dik: zamana yay
        for j in range(n):
            order = (cand[np.argsort(np.abs(cand - targets[j]))] if name == "upright"
                     else cand[np.argsort(np.abs(t[cand] - np.linspace(15, 35, n)[j]))])           # orta: açıya yay
            for i in order:
                if ok(i):
                    picked.append((int(i), name))
                    break
    return picked


def prep_video(name, wanted=None, groups=None, out_dir=VAL_DIR, video=None, data_dir=OUT, stem=None):
    """wanted: işlenecek kare indeksleri (None -> temel grup: eşit aralıklı 10 kare). groups: {kare: grup adı}.
    video / data_dir / stem: başka bir videonun dosyalarını kullanmak için (ör. Pexels: data_dir=outputs/_pexels_squat, stem='squat')."""
    video = video or find_video(name)
    paths = {k: data_dir / f"{stem or name}_{k}" for k in ("angles.csv", "landmarks.csv", "meta.json")}
    if video is None or not all(p.exists() for p in paths.values()):
        print(f"{name}: video veya pose_extract/angles çıktısı yok, atlandı.")
        return []
    ang = pd.read_csv(paths["angles.csv"])
    lmdf = pd.read_csv(paths["landmarks.csv"])
    lm, detected = landmarks_array(lmdf), lmdf["detected"].to_numpy()
    meta = json.loads(paths["meta.json"].read_text(encoding="utf-8"))
    wanted = set(int(i) for i in (pick_frames(len(ang)) if wanted is None else wanted))

    rows, cap = [], cv2.VideoCapture(str(video))
    for i in range(max(wanted) + 1):             # sıralı okuma: arama (seek) hatalarından kaçınır
        ok, frame = cap.read()
        if not ok:
            break
        if i not in wanted:
            continue
        fname = f"{name}_f{i:05d}.png"
        imwrite(out_dir / fname, frame)
        over = frame.copy()
        if detected[i]:
            draw_skeleton(over, lm[i], meta["side"])
        a = ang.iloc[i]
        label = f"trunk {a.trunk_smooth:.1f}  knee {a.knee_smooth:.1f}  elbow {a.elbow_smooth:.1f}"
        cv2.putText(over, label, (12, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(over, label, (12, 34), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2, cv2.LINE_AA)
        imwrite(out_dir / "overlay" / fname, over)
        row = {"video": name, "frame_idx": i, "time_sec": round(float(a.t_sec), 3), "side": meta["side"],
               "facing": meta["facing"], "image": fname}
        if groups is not None:
            row["group"] = groups[i]
        row.update({f"{g}_manual_deg": "" for g in ANGLES})                       # SİZ dolduracaksınız
        row.update({f"{g}_sys_deg": round(float(a[f"{g}_smooth"]), 2) for g in ANGLES})   # sistem (yumuşatılmış)
        row.update({f"{g}_sys_raw_deg": round(float(a[f"{g}_interp"]), 2) for g in ANGLES})  # sistem (tek kare)
        rows.append(row)
    cap.release()
    print(f"{name}: {len(rows)} kare kaydedildi (kareler: {sorted(wanted)})")
    return rows


def write_template(csv_path, rows, force_note=""):
    if csv_path.exists():
        shutil.copy(csv_path, csv_path.with_suffix(".csv.bak"))
    # İlk satırdaki 'sep=,' ipucu Excel'in (Türkçe sürüm dahil) virgülü ayırıcı olarak görmesini sağlar;
    # validation_eval.py bu satırı atlar ve ';' ile kaydedilmiş dosyaları da okur.
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        f.write("sep=,\n")
        pd.DataFrame(rows).to_csv(f, index=False)


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--extra", action="store_true", help="yüksek açılı ek doğrulama karelerini hazırla (temel gruba dokunmaz)")
    ap.add_argument("--pexels", action="store_true", help="ikinci kişi (videos/squat_pexels.mp4) için kalibrasyon testi kareleri")
    ap.add_argument("--force", action="store_true", help="mevcut şablonun üzerine yaz (eskisi .bak olarak saklanır)")
    args = ap.parse_args(argv)
    if args.pexels:      # ikinci kişi: outputs/validation/pexels/ + manual_angles_pexels.csv; diğer gruplara dokunmaz
        csv_path, pdir, data = VAL_DIR / "manual_angles_pexels.csv", VAL_DIR / "pexels", OUT / "_pexels_squat"
        if csv_path.exists() and not args.force:
            print(f"{csv_path} zaten var; dokunulmadı. (Yenilemek için --force)")
            return 1
        a = pd.read_csv(data / "squat_angles.csv")
        meta = json.loads((data / "squat_meta.json").read_text(encoding="utf-8"))
        picks = pick_pexels(a["trunk_smooth"].to_numpy(), a["knee_smooth"].to_numpy(), meta["fps"])
        print("pexels: seçilen kareler (kare, grup, gövde°): " + ", ".join(f"({i}, {g}, {a['trunk_smooth'][i]:.0f})" for i, g in sorted(picks)))
        (pdir / "overlay").mkdir(parents=True, exist_ok=True)
        rows = prep_video("pexels", wanted=[i for i, _ in picks], groups=dict(picks), out_dir=pdir,
                          video=OUT.parent / "videos" / "squat_pexels.mp4", data_dir=data, stem="squat")
        if not rows:
            return 1
        write_template(csv_path, rows)
        print(f"\nŞablon yazıldı: {csv_path}\nSıradaki adım: python src/manual_annotate.py --group pexels")
        return 0
    csv_path = VAL_DIR / ("manual_angles_extra.csv" if args.extra else "manual_angles.csv")
    if csv_path.exists() and not args.force:
        print(f"{csv_path} zaten var; elle girdiğiniz ölçümler silinmesin diye dokunulmadı. (Yenilemek için --force)")
        return 1

    if not args.extra:
        (VAL_DIR / "overlay").mkdir(parents=True, exist_ok=True)
        rows = [r for n in VIDEO_NAMES for r in prep_video(n)]
    else:
        base = read_manual_csv(VAL_DIR / "manual_angles.csv") if (VAL_DIR / "manual_angles.csv").exists() else pd.DataFrame(columns=["video", "frame_idx"])
        (EXTRA_DIR / "overlay").mkdir(parents=True, exist_ok=True)
        rows = []
        for n in VIDEO_NAMES:
            p = OUT / f"{n}_angles.csv"
            if not p.exists():
                print(f"{n}: açı dosyası yok, atlandı.")
                continue
            a = pd.read_csv(p)
            meta = json.loads((OUT / f"{n}_meta.json").read_text(encoding="utf-8"))
            if not a["trunk_smooth"].max() >= 20:
                print(f"{n}: gövde eğimi hiç 20°'ye ulaşmıyor (maks {a['trunk_smooth'].max():.1f}°); ek kare seçilmedi.")
                continue
            existing = base[base.video == n].frame_idx.astype(int).tolist()
            picks = pick_extra(a["trunk_smooth"].to_numpy(), meta["fps"], existing)
            print(f"{n}: seçilen ek kareler (kare, grup, gövde°): " +
                  ", ".join(f"({i}, {g}, {a['trunk_smooth'][i]:.0f})" for i, g in picks))
            rows += prep_video(n, wanted=[i for i, _ in picks], groups=dict(picks), out_dir=EXTRA_DIR)
    if not rows:
        print("Hiç kare hazırlanamadı. Önce pose_extract.py ve angles.py çalıştırılmalı.")
        return 1
    write_template(csv_path, rows)
    cmd = "python src/manual_annotate.py --group extra" if args.extra else "`python src/validation_eval.py`"
    print(f"\nŞablon yazıldı: {csv_path}\n"
          f"Sıradaki adım: kareleri ölç ({'araç: ' + cmd if args.extra else 'PNG’leri Kinovea/açıölçerle ölç, *_manual_deg sütunlarını doldur, sonra ' + cmd}). "
          f"Ölçülemeyen hücreyi boş bırakabilirsin.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
