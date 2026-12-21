"""
pose_extract.py - Videodan MediaPipe PoseLandmarker (yeni Tasks API) ile iskelet noktalarını çıkarır.

Çıktılar (outputs/):
  <ad>_landmarks.csv : her kare için 33 noktanın x, y (PİKSEL cinsinden) ve visibility değerleri
  <ad>_meta.json     : fps, çözünürlük, kullanılan vücut yarısı (taraf) ve kişinin baktığı yön
  <ad>_skeleton.mp4  : iskelet çizilmiş video

Koordinat notu:
  * MediaPipe x,y'yi 0-1 arasında (görüntü genişlik/yüksekliğine göre) verir. Açı hesabı için
    bunları piksele çeviriyoruz; yoksa dikdörtgen kareler açıları bozar.
  * Görüntü koordinatında x sağa, y AŞAĞI doğru artar. z kullanılmaz (tek kameradan güvenilmez).

Kullanım:  python src/pose_extract.py            (videos/ içindeki standing, squat, stoop)
           python src/pose_extract.py squat      (tek video, ad veya dosya yolu)
"""
import json
import sys
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np
import pandas as pd
from mediapipe.tasks.python import BaseOptions, vision

from common import (LANDMARK_NAMES, MODEL, OUT, VIDEO_NAMES, VIS_THR, find_video)

SIDE_PARTS = ["shoulder", "elbow", "wrist", "hip", "knee", "ankle"]
LM_COLS = [f"{n}_{c}" for n in LANDMARK_NAMES for c in ("x", "y", "vis")]
CONNECTIONS = [(c.start, c.end) for c in vision.PoseLandmarksConnections.POSE_LANDMARKS]


def make_landmarker():
    """VIDEO modunda PoseLandmarker (kareler arası takip yapar). Modeli bellekten veriyoruz,
    çünkü model_asset_path Türkçe karakterli klasör yollarında sorun çıkarabilir."""
    if not MODEL.exists():
        raise FileNotFoundError(f"Model dosyası yok: {MODEL}")
    opts = vision.PoseLandmarkerOptions(
        base_options=BaseOptions(model_asset_buffer=MODEL.read_bytes()),
        running_mode=vision.RunningMode.VIDEO, num_poses=1)
    return vision.PoseLandmarker.create_from_options(opts)


def _to_row(i, fps, result, w, h):
    """Bir karenin sonucunu tek satırlık sözlüğe çevirir (bulunamadıysa NaN)."""
    vals = np.full((33, 3), np.nan)
    detected = bool(result.pose_landmarks)
    if detected:
        for k, p in enumerate(result.pose_landmarks[0]):
            vis = np.nan if p.visibility is None else p.visibility
            vals[k] = (p.x * w, p.y * h, vis)
    row = {"frame": i, "t_sec": i / fps, "detected": detected}
    row.update(zip(LM_COLS, vals.ravel()))
    return row


def detect_video(path, max_side=None, transform=None, snapshot_frac=None, stride=1, max_seconds=None, keep_frames=(),
                 on_frame=None):
    """Videoyu kare kare okuyup landmark çıkarır.
      max_side      : verilirse kareler uzun kenarı bu değere küçültülür (hız için)
      transform     : RGB kare -> RGB kare fonksiyonu (bozulma testinde kullanılır)
      snapshot_frac : verilirse (örn. 0.5) o orandaki karenin (bozulmuş) kopyası info'ya konur
      stride        : her stride'ıncı kare işlenir (2 = 60 fps video 30 fps gibi işlenir); fps buna göre bölünür
      max_seconds   : verilirse videonun yalnızca ilk bu kadar saniyesi işlenir
      keep_frames   : işlenen kare numaraları kümesi; bu karelerin (bozulmuş) kopyası info["kept"][i]'ye konur
      on_frame      : isteğe bağlı geri çağrı on_frame(işlenen_kare_sayısı, tahmini_toplam); yalnızca ilerleme göstermek içindir
    Döner: (landmark DataFrame'i, info sözlüğü)."""
    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise IOError(f"Video açılamadı: {path}")
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    fps = src_fps / stride                                      # işlenen karelerin etkin fps'i
    n_src = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    if max_seconds:
        n_src = min(n_src, int(max_seconds * src_fps))
    snap_idx = None if snapshot_frac is None else int(n_src / stride * snapshot_frac)
    rows, snapshot, kept, w, h = [], None, {}, 0, 0
    with make_landmarker() as lm:
        for src_i in range(n_src if max_seconds else 10 ** 9):
            ok, bgr = cap.read()
            if not ok:
                break
            if src_i % stride:
                continue
            i = src_i // stride                                 # işlenen kare sayacı
            rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
            if max_side and max(rgb.shape[:2]) > max_side:
                s = max_side / max(rgb.shape[:2])
                rgb = cv2.resize(rgb, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
            if transform is not None:
                rgb = transform(rgb)
            h, w = rgb.shape[:2]
            img = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
            result = lm.detect_for_video(img, int(i * 1000 / fps))  # zaman damgası (ms) artan olmalı
            rows.append(_to_row(i, fps, result, w, h))
            if on_frame is not None:
                on_frame(len(rows), max(1, n_src // stride))
            if i == snap_idx:
                snapshot = rgb.copy()
            if i in keep_frames:
                kept[i] = rgb.copy()
    cap.release()
    if not rows:
        raise IOError(f"Videodan hiç kare okunamadı: {path}")
    info = {"fps": float(fps), "width": w, "height": h, "n_frames": len(rows),
            "snapshot": snapshot, "snapshot_idx": snap_idx, "kept": kept}
    return pd.DataFrame(rows), info


def landmarks_array(df):
    """DataFrame -> (kare, 33, 3) dizisi; son eksen = (x_px, y_px, visibility)."""
    return df[LM_COLS].to_numpy(dtype=float).reshape(len(df), 33, 3)


def choose_side(df):
    """Kameraya yakın taraf = omuz-dirsek-bilek-kalça-diz-ayak bileği ortalama visibility'si
    daha yüksek olan vücut yarısı. Döner: (taraf, {sol ort., sağ ort.})."""
    mean_vis = {}
    for side in ("left", "right"):
        v = df[[f"{side}_{p}_vis" for p in SIDE_PARTS]].to_numpy(dtype=float)
        mean_vis[side] = float(np.nanmean(v)) if np.isfinite(v).any() else float("nan")
    # NaN karşılaştırması False verir -> hiç landmark yoksa varsayılan 'left' (meta'da reliable=False olur)
    side = "right" if mean_vis["right"] > mean_vis["left"] else "left"
    return side, mean_vis


def _median_diff(df, a, b, thr=VIS_THR):
    """a_x - b_x farkının medyanı (ikisinin de visibility'si yeterli karelerde)."""
    good = (df[f"{a}_vis"] >= thr) & (df[f"{b}_vis"] >= thr)
    d = (df[f"{a}_x"] - df[f"{b}_x"])[good]
    return float(d.median()) if len(d) else float("nan")


def estimate_facing(df, side):
    """Kişinin baktığı yön: BURUN, kalçanın hangi tarafındaysa o yöne bakıyordur.
    Tüm videodaki (burun_x - kalça_x) medyanı kullanılır. Döner: (+1 sağa / -1 sola, bilgi).
    Çapraz kontrol: ayak parmağı ucu (foot_index) ayak bileğinin önündedir; ikisi çelişirse uyarı."""
    nose_hip = _median_diff(df, "nose", f"{side}_hip")
    foot = _median_diff(df, f"{side}_foot_index", f"{side}_ankle")
    sign = -1 if nose_hip < 0 else 1              # NaN ise +1 varsayılır (reliable False olur)
    agrees = None if np.isnan(nose_hip) or np.isnan(foot) else bool(np.sign(nose_hip) == np.sign(foot))
    return sign, {"nose_minus_hip_px": nose_hip, "foot_minus_ankle_px": foot, "foot_check_agrees": agrees}


def analyze_pose(df):
    """Taraf + bakış yönü + güvenilirlik bilgisini tek sözlükte toplar (meta.json'a girer)."""
    side, mean_vis = choose_side(df)
    sign, facing_info = estimate_facing(df, side)
    detected = int(df["detected"].sum())
    return {"side": side, "mean_vis_left": mean_vis["left"], "mean_vis_right": mean_vis["right"],
            "facing": "right" if sign > 0 else "left", "facing_sign": sign, **facing_info,
            "frames_total": len(df), "frames_no_pose": len(df) - detected,
            "reliable": detected > 0 and not np.isnan(facing_info["nose_minus_hip_px"])}


# ---------------------------------------------------------------- çizim
def draw_skeleton(img_bgr, pts, side, thr=VIS_THR):
    """pts: (33,3) = (x, y, vis). Gri: tüm iskelet; renkli kalın: açılarda kullanılan taraf.
    Visibility'si eşiğin altındaki noktalar/çizgiler çizilmez (açı hesabıyla tutarlı)."""
    ok = pts[:, 2] >= thr
    xy = np.nan_to_num(pts[:, :2]).astype(int)
    for a, b in CONNECTIONS:
        if ok[a] and ok[b]:
            cv2.line(img_bgr, tuple(xy[a]), tuple(xy[b]), (170, 170, 170), 2, cv2.LINE_AA)
    idx = {p: LANDMARK_NAMES.index(f"{side}_{p}") for p in SIDE_PARTS}
    chains = [(("hip", "shoulder"), (60, 120, 235)),        # gövde (turuncu, BGR)
              (("shoulder", "elbow"), (214, 120, 42)), (("elbow", "wrist"), (214, 120, 42)),   # kol (mavi)
              (("hip", "knee"), (122, 175, 27)), (("knee", "ankle"), (122, 175, 27))]           # bacak (yeşil)
    for (p, q), col in chains:
        if ok[idx[p]] and ok[idx[q]]:
            cv2.line(img_bgr, tuple(xy[idx[p]]), tuple(xy[idx[q]]), col, 5, cv2.LINE_AA)
    for k in idx.values():
        if ok[k]:
            cv2.circle(img_bgr, tuple(xy[k]), 7, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.circle(img_bgr, tuple(xy[k]), 7, (40, 40, 40), 1, cv2.LINE_AA)
    return img_bgr


def write_skeleton_video(video_path, df, meta, out_path):
    """Videoyu ikinci kez okuyup (taraf/yön tüm videoya bakılarak belirlendi) iskeleti çizer."""
    arr = landmarks_array(df)
    cap = cv2.VideoCapture(str(video_path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    writer = None
    for i in range(len(df)):
        ok, frame = cap.read()
        if not ok:
            break
        if writer is None:
            h, w = frame.shape[:2]
            writer = cv2.VideoWriter(str(out_path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))
            if not writer.isOpened():
                raise IOError(f"Çıktı videosu açılamadı: {out_path}")
        if df["detected"].iloc[i]:
            draw_skeleton(frame, arr[i], meta["side"])
        text = f"frame {i} | side: {meta['side']} | facing: {meta['facing']}"
        if not df["detected"].iloc[i]:
            text += " | NO POSE"
        cv2.putText(frame, text, (12, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 4, cv2.LINE_AA)
        cv2.putText(frame, text, (12, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
        writer.write(frame)
    cap.release()
    if writer is not None:
        writer.release()


# ---------------------------------------------------------------- ana akış
def process(video_path):
    video_path = Path(video_path)
    name = video_path.stem
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"\n=== {name}: {video_path}")
    df, info = detect_video(video_path)
    meta = {"video": str(video_path), "fps": info["fps"], "width": info["width"],
            "height": info["height"], **analyze_pose(df)}
    df.to_csv(OUT / f"{name}_landmarks.csv", index=False, float_format="%.4f")
    (OUT / f"{name}_meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    write_skeleton_video(video_path, df, meta, OUT / f"{name}_skeleton.mp4")

    print(f"  kare: {meta['frames_total']}  fps: {info['fps']:.2f}  çözünürlük: {info['width']}x{info['height']}")
    print(f"  landmark bulunamayan kare: {meta['frames_no_pose']} ({100 * meta['frames_no_pose'] / meta['frames_total']:.1f}%)")
    print(f"  taraf: {meta['side']} (ort. visibility sol={meta['mean_vis_left']:.3f}, sağ={meta['mean_vis_right']:.3f})")
    print(f"  kişi {meta['facing']} yöne bakıyor (burun-kalça medyanı {meta['nose_minus_hip_px']:.1f} px)")
    if not meta["reliable"]:
        print("  UYARI: landmark/bakış yönü güvenilir şekilde belirlenemedi.")
    if meta["foot_check_agrees"] is False:
        print("  UYARI: ayak parmağı yönü burun-kalça tahminiyle çelişiyor; bakış yönünü videoda gözle doğrulayın.")
    if info["width"] < info["height"]:
        print("  Not: video dikey (portre) kaydedilmiş; sorun değil, açılar piksel oranıyla hesaplanır.")
    return meta


def main(argv):
    if argv:
        targets = [Path(a) if Path(a).exists() else find_video(a) for a in argv]
        missing = [a for a, t in zip(argv, targets) if t is None]
        if missing:
            print(f"Video bulunamadı: {missing}")
            return 1
    else:
        targets = [p for p in (find_video(n) for n in VIDEO_NAMES) if p is not None]
        if not targets:
            print("videos/ klasöründe standing.mp4, squat.mp4, stoop.mp4 bulunamadı. Videoları koyup tekrar çalıştırın.")
            return 1
    for t in targets:
        process(t)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
