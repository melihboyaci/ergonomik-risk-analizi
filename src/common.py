"""
common.py - Tüm betiklerin paylaştığı yollar, sabitler ve küçük yardımcılar.

Not: ERGO_VIDEOS / ERGO_OUT ortam değişkenleri yalnızca kodu proje dışında denemek içindir;
normal kullanımda videolar `videos/`, çıktılar `outputs/` klasörüne gider.
"""
import io
import os
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

# Windows konsolu (cp1254) bazı Unicode karakterleri (≥, → ...) yazamaz; çökmek yerine '?' bassın.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(errors="replace")

ROOT = Path(__file__).resolve().parent.parent
VIDEOS = Path(os.environ.get("ERGO_VIDEOS", ROOT / "videos"))
OUT = Path(os.environ.get("ERGO_OUT", ROOT / "outputs"))
MODEL = ROOT / "models" / "pose_landmarker_full.task"

VIDEO_NAMES = ["standing", "squat", "stoop"]     # beklenen videolar
VIDEO_EXTS = [".mp4", ".mov", ".m4v", ".avi"]
ANGLES = ["trunk", "knee", "elbow"]              # gövde, diz, dirsek
VIS_THR = 0.5                                    # bunun altındaki visibility "güvenilmez" sayılır

# MediaPipe PoseLandmarker'ın 33 noktasının adları (sıra = landmark indeksi)
LANDMARK_NAMES = [
    "nose", "left_eye_inner", "left_eye", "left_eye_outer", "right_eye_inner", "right_eye",
    "right_eye_outer", "left_ear", "right_ear", "mouth_left", "mouth_right", "left_shoulder",
    "right_shoulder", "left_elbow", "right_elbow", "left_wrist", "right_wrist", "left_pinky",
    "right_pinky", "left_index", "right_index", "left_thumb", "right_thumb", "left_hip",
    "right_hip", "left_knee", "right_knee", "left_ankle", "right_ankle", "left_heel",
    "right_heel", "left_foot_index", "right_foot_index",
]
assert len(LANDMARK_NAMES) == 33


def find_video(name):
    """videos/<name>.(mp4|mov|...) dosyasını bulur; yoksa None döner."""
    for ext in VIDEO_EXTS:
        p = VIDEOS / f"{name}{ext}"
        if p.exists():
            return p
    return None


def imwrite(path, img_bgr):
    """cv2.imwrite Türkçe karakterli yollarda (ör. 'disiplinlerarası') sessizce başarısız olur;
    bu yüzden PNG'yi bellekte kodlayıp dosyaya kendimiz yazıyoruz."""
    ok, buf = cv2.imencode(Path(path).suffix or ".png", img_bgr)
    if not ok:
        raise IOError(f"Görüntü kodlanamadı: {path}")
    buf.tofile(str(path))


def read_manual_csv(path):
    """manual_angles.csv'yi esnek okur (Türkçe Excel ';' ayırıcı + ondalık virgül ile kaydedebilir).
    İlk satırda 'sep=,' ipucu varsa atlar. Sayısal olmayan/boş hücreler NaN olur."""
    text = Path(path).read_text(encoding="utf-8-sig")
    lines = text.splitlines()
    if lines and lines[0].lower().startswith("sep="):
        lines = lines[1:]
    sep = ";" if lines[0].count(";") > lines[0].count(",") else ","
    df = pd.read_csv(io.StringIO("\n".join(lines)), sep=sep, dtype=str)
    for c in df.columns:
        if c.endswith("_deg") or c in ("time_sec", "frame_idx"):
            s = df[c].astype(str).str.strip().str.replace(",", ".", regex=False)
            df[c] = pd.to_numeric(s, errors="coerce")
    return df
