"""
make_deploy_videos.py - Yayın (deploy) dalı için videoları hazırlar: yüzler kalıcı bulanıklaştırılır,
video 720p / 30 fps'e sıkıştırılır. Özgün videolar depoya girmez (yerelde kalır).

Yüz yeri, özgün videonun poz noktalarından (yüz noktaları 0-10) alınır; bulanıklık videonun içine yazılır,
yani yayınlanan dosyada yüz geri getirilemez. Kare kare: önceki ve sonraki karenin yüz kutusu da eklenir (hızlı baş
hareketinde kenar açıkta kalmasın diye).

Kullanım (özgün videolar ve poz CSV'leri başka bir klasördeyse yolları verin):
  python scripts/make_deploy_videos.py --ffmpeg <ffmpeg.exe> --src D:/.../videos --landmarks D:/.../outputs
Poz CSV'si yoksa (ör. squat_pexels) --landmarks klasöründe <ad>_landmarks.csv aranır; bulunamazsa video atlanır.
"""
import argparse
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
FACE = list(range(11))                     # burun, gözler, kulaklar, ağız (poz noktası 0-10)
THR = 0.3
OUT_H, OUT_FPS = 1280, 30                  # 720x1280 dikey (kaynak 1080x1920)


def face_boxes(lm, w, h):
    """Her kare için yüz dairesi (cx, cy, r); poz bulunamayan karede en yakın önceki/sonraki değer."""
    names = ["nose", "left_eye_inner", "left_eye", "left_eye_outer", "right_eye_inner", "right_eye",
             "right_eye_outer", "left_ear", "right_ear", "mouth_left", "mouth_right"]
    xs = np.stack([lm[f"{n}_x"].to_numpy() for n in names], 1)
    ys = np.stack([lm[f"{n}_y"].to_numpy() for n in names], 1)
    vis = np.stack([lm[f"{n}_vis"].to_numpy() for n in names], 1)
    out = np.full((len(lm), 3), np.nan)
    for i in range(len(lm)):
        ok = (vis[i] >= THR) & np.isfinite(xs[i])
        if ok.any():
            x, y = xs[i][ok], ys[i][ok]
            span = max(np.ptp(x), np.ptp(y), 0.07 * max(h, w))
            out[i] = (x.mean(), y.mean(), span * 1.6)      # alın, çene ve saç için geniş pay
    return pd.DataFrame(out).ffill().bfill().to_numpy()


def blur_circle(img, cx, cy, r):
    h, w = img.shape[:2]
    x0, x1, y0, y1 = int(max(0, cx - r)), int(min(w, cx + r)), int(max(0, cy - r)), int(min(h, cy + r))
    if x1 <= x0 or y1 <= y0:
        return
    roi = img[y0:y1, x0:x1]
    small = cv2.resize(roi, (max(2, roi.shape[1] // 14), max(2, roi.shape[0] // 14)), interpolation=cv2.INTER_AREA)
    pix = cv2.resize(small, (roi.shape[1], roi.shape[0]), interpolation=cv2.INTER_LINEAR)
    k = (min(roi.shape[:2]) // 3) | 1
    pix = cv2.GaussianBlur(pix, (k, k), 0)
    yy, xx = np.ogrid[y0:y1, x0:x1]
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2) / r
    m = np.clip((1.0 - d) / 0.2, 0, 1)[..., None]       # kenar yumuşak geçişli
    img[y0:y1, x0:x1] = (pix * m + roi * (1 - m)).astype(np.uint8)


def process(src, lm_csv, dst, ffmpeg):
    cap = cv2.VideoCapture(str(src))
    fps = cap.get(cv2.CAP_PROP_FPS)
    w, h, n = int(cap.get(3)), int(cap.get(4)), int(cap.get(7))
    step = max(1, round(fps / OUT_FPS))
    lm = pd.read_csv(lm_csv)
    boxes = face_boxes(lm, w, h)
    out_w = int(round(w * OUT_H / h / 2)) * 2
    cmd = [ffmpeg, "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{out_w}x{OUT_H}",
           "-r", str(OUT_FPS), "-i", "-", "-an", "-c:v", "libx264", "-preset", "slow", "-crf", "27",
           "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dst)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    i, written = 0, 0
    while True:
        ok, img = cap.read()
        if not ok:
            break
        if i % step == 0:
            j = min(i, len(boxes) - 1)
            for k in (j - 1, j, j + 1):                  # komşu kare kutuları da
                if 0 <= k < len(boxes):
                    blur_circle(img, *boxes[k])
            proc.stdin.write(cv2.resize(img, (out_w, OUT_H), interpolation=cv2.INTER_AREA).tobytes())
            written += 1
        i += 1
    proc.stdin.close()
    proc.wait()
    cap.release()
    print(f"{src.name}: {n} kare {fps:.1f} fps {w}x{h} -> {written} kare {OUT_FPS} fps {out_w}x{OUT_H}, "
          f"{Path(dst).stat().st_size / 1e6:.1f} MB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", required=True, help="özgün videoların klasörü")
    ap.add_argument("--landmarks", required=True, help="<ad>_landmarks.csv dosyalarının klasörü")
    ap.add_argument("--ffmpeg", default="ffmpeg")
    ap.add_argument("--names", nargs="+", default=["standing", "squat", "stoop", "squat_pexels"])
    ap.add_argument("--out", default=str(ROOT / "videos"))
    a = ap.parse_args()
    Path(a.out).mkdir(parents=True, exist_ok=True)
    for name in a.names:
        src, lm = Path(a.src) / f"{name}.mp4", Path(a.landmarks) / f"{name}_landmarks.csv"
        if not src.exists() or not lm.exists():
            print(f"{name}: kaynak ya da poz CSV'si yok, atlandı ({src}, {lm})", file=sys.stderr)
            continue
        process(src, lm, Path(a.out) / f"{name}.mp4", a.ffmpeg)


if __name__ == "__main__":
    main()
