"""
analysis.py - Uygulamanın (app/app.py) ve betiklerin ortak çekirdeği. Streamlit'e bağımlı değildir.

  * load_or_extract  : videonun poz çıkarımı (önbellekli; ön test çıktısı varsa salt okunur kullanılır)
  * compute_series   : gövde, diz, dirsek, üst kol açıları + diz güvenilirliği (ön testle aynı yöntem, 9 kare yumuşatma)
  * calibration_*    : kişiye özel gövde kalibrasyonu (dik duruş ofseti)
  * risky_frames     : REBA'ya göre en riskli, birbirinden uzak kareler
  * read_frame / draw / blur_faces : kare görüntüleme
  * detect_image / degrade : dayanıklılık sekmesi için tek kare poz kestirimi ve bozulma

Ön test dosyaları ve outputs/ altındaki ön test sonuçları yalnızca OKUNUR; yeni dosyalar app_cache/ ve
outputs/final/ altına yazılır.
"""
import hashlib
import json
import os
from pathlib import Path

import albumentations as A
import cv2
import mediapipe as mp
import numpy as np
import pandas as pd
from mediapipe.tasks.python import BaseOptions, vision

from angles import compute_angles, trunk_angle, upper_arm_series
from common import LANDMARK_NAMES, MODEL, OUT, ROOT, VIS_THR
from pose_extract import analyze_pose, detect_video, draw_skeleton, landmarks_array
from reba import RebaInput, score

CACHE = ROOT / "app_cache"
# Yayın dalı: poz çıkarımı bulutta yeniden çalışmaz; önbellek (app_cache/) depoyla gelir. Yeni video işlemek için
# yerelde ERGO_ALLOW_EXTRACT=1 verin (scripts/build_pose_cache.py bunu yapar).
ALLOW_EXTRACT = os.environ.get("ERGO_ALLOW_EXTRACT") == "1"
FINAL = OUT / "final"
SMOOTH = 9                 # ön testte kullanılan pencere (60 fps'te ~0,15 s)
HI_VIS = 0.8               # sessiz hata: "yüksek güven" eşiği (ön test degradation_test.py ile aynı)
SILENT_DEV_DEG = 10.0


# ---------------------------------------------------------------- poz çıkarımı (önbellekli)
def video_info(path):
    cap = cv2.VideoCapture(str(path))
    info = {"fps": cap.get(cv2.CAP_PROP_FPS) or 30.0, "n_frames": int(cap.get(cv2.CAP_PROP_FRAME_COUNT)),
            "width": int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), "height": int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))}
    cap.release()
    return info


def _rel(path):
    """Önbellek dosyalarına makineden bağımsız (göreli, / ayraçlı) yol yazılır."""
    p = Path(path).resolve()
    try:
        return p.relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return p.name


def _cache_key(path):
    p = Path(path)
    st = p.stat()
    h = hashlib.sha1()
    h.update(f"{p.name}|{st.st_size}".encode())
    with open(p, "rb") as f:                      # içerik parmak izi: ilk 1 MB
        h.update(f.read(1 << 20))
    return h.hexdigest()[:16]


def _pretest_result(path):
    """Ön testte aynı video işlendiyse (outputs/<ad>_landmarks.csv) onu salt okunur kullan."""
    p = Path(path)
    meta_p, lm_p = OUT / f"{p.stem}_meta.json", OUT / f"{p.stem}_landmarks.csv"
    if not (meta_p.exists() and lm_p.exists()):
        return None
    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    if Path(meta.get("video", "")).name != p.name:
        return None
    if abs(meta.get("frames_total", -1) - video_info(p)["n_frames"]) > 2:
        return None
    return pd.read_csv(lm_p), meta


def load_or_extract(path, progress=None, on_frame=None, cache_key=None):
    """Döner: (landmark DataFrame, meta, kaynak). kaynak: 'ön test çıktısı' | 'önbellek' | 'yeni çıkarım'.
    on_frame: ilerleme geri çağrısı (bkz. detect_video). cache_key: verilirse ön test çıktısına bakılmaz ve önbellek
    klasörü bu anahtarla adlandırılır (yüklenen videolar için içerik hash'i); verilmezse davranış eskisiyle aynıdır."""
    if cache_key is None:
        pre = _pretest_result(path)
        if pre is not None:
            return pre[0], pre[1], "ön test çıktısı"
    key = cache_key or _cache_key(path)
    d = CACHE / key
    if (d / "landmarks.csv").exists() and (d / "meta.json").exists():
        return pd.read_csv(d / "landmarks.csv"), json.loads((d / "meta.json").read_text(encoding="utf-8")), "önbellek"
    if not ALLOW_EXTRACT and cache_key is None:        # yayın dalı: hazır videolarda çıkarım kapalı; yüklenen videolarda (cache_key) açık
        raise FileNotFoundError(f"{Path(path).name} için poz önbelleği yok ve bu yayında poz çıkarımı kapalı "
                                f"(scripts/build_pose_cache.py ile yerelde üretilir).")
    if progress:
        progress("Poz çıkarımı yapılıyor (video ilk kez işleniyor)...")
    df, info = detect_video(path, on_frame=on_frame)
    meta = {"video": _rel(path), "fps": info["fps"], "width": info["width"], "height": info["height"], **analyze_pose(df)}
    d.mkdir(parents=True, exist_ok=True)
    df.to_csv(d / "landmarks.csv", index=False, float_format="%.4f")
    (d / "meta.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return df, meta, "yeni çıkarım"


# ---------------------------------------------------------------- açı serileri
def compute_series(lm, meta, smooth=SMOOTH):
    """Kare başına açılar. Sütunlar: frame, t_sec, trunk, knee, elbow, upper_arm (yumuşatılmış),
    knee_filled, ankle_vis, ankle_ok, trunk_vis."""
    side, f = meta["side"], meta["facing_sign"]
    ang, _ = compute_angles(lm, side, f, smooth)
    ua = upper_arm_series(lm, side, f, smooth)
    s = pd.DataFrame({"frame": ang["frame"], "t_sec": ang["t_sec"], "trunk": ang["trunk_smooth"],
                      "knee": ang["knee_smooth"], "elbow": ang["elbow_smooth"], "upper_arm": ua["upperarm_smooth"],
                      "trunk_raw": ang["trunk_raw"], "knee_filled": ang["knee_filled"].astype(bool)})
    s["ankle_vis"] = lm[f"{side}_ankle_vis"].to_numpy()
    s["ankle_ok"] = (s["ankle_vis"] >= VIS_THR) & ~s["knee_filled"]
    s["trunk_vis"] = np.fmin(lm[f"{side}_shoulder_vis"], lm[f"{side}_hip_vis"]).to_numpy()
    return s


# ---------------------------------------------------------------- kalibrasyon
def calibration_from_range(series, t0, t1):
    """[t0, t1] saniye aralığındaki ortalama gövde açısı = ofset. Döner: (ofset, std, uyarı veya None)."""
    m = (series["t_sec"] >= t0) & (series["t_sec"] <= t1)
    seg = series.loc[m, "trunk"].dropna()
    if len(seg) < 5:
        return 0.0, float("nan"), "Seçilen aralıkta yeterli kare yok; kalibrasyon uygulanmadı."
    off, sd = float(seg.mean()), float(seg.std())
    warn = None
    if sd > 3 or abs(off) > 15:
        warn = (f"Seçilen aralık dik duruş gibi görünmüyor (ortalama {off:.1f}°, sapma {sd:.1f}°). "
                "Ayrı bir dik duruş videosu ya da 'en sakin dik bölüm' seçeneğini kullanın.")
    return off, sd, warn


def calibration_auto(series, win_s=1.0, fps=None, max_abs=15.0, max_sd=2.0):
    """En sakin dik bölüm (uygulamanın varsayılan kalibrasyonu).

    win_s saniyelik kayan pencereler içinde ortalaması |ortalama| < max_abs ve standart sapması < max_sd olanlar
    aday ("|açı| küçük" koşulu); aralarından açının en az değiştiği (sd'si en küçük) pencere seçilir. |açı|'ya ek
    ağırlık verilmez: kişinin dik duruşu kamerada 0° değildir (ofset bunun için var), 0'a yakın pencereyi
    ödüllendirmek squat'ta kollar hareket ederken ölçülen −1,6°'lik bir anı seçtiriyordu.
    Aday yoksa ofset 0 (kalibrasyon kapalı) ve uyarı döner. Döner: (ofset, sd, (t0, t1) veya None, uyarı veya None)."""
    fps = fps or 1 / np.median(np.diff(series["t_sec"]))
    w = max(5, int(round(win_s * fps)))
    y = series["trunk"]
    mean, sd = y.rolling(w).mean(), y.rolling(w).std()
    ok = (mean.abs() < max_abs) & (sd < max_sd)
    cand = sd[ok]
    if cand.dropna().empty:
        return 0.0, float("nan"), None, "Dik duruş bölümü bulunamadı; kalibrasyon uygulanmadı."
    end = int(cand.idxmin())
    start = end - w + 1
    t0, t1 = float(series["t_sec"].iloc[start]), float(series["t_sec"].iloc[end])
    return float(mean.iloc[end]), float(sd.iloc[end]), (t0, t1), None


# ---------------------------------------------------------------- REBA: kare puanı ve riskli kareler
def frame_reba(row, offset, user=None):
    """Bir kare için REBA sonucu. user: RebaInput alanları (kullanıcı girdileri); yoksa varsayılanlar."""
    user = dict(user or {})
    inp = RebaInput(trunk_deg=float(row["trunk"] - offset), upper_arm_deg=float(row["upper_arm"]),
                    elbow_deg=float(row["elbow"]), knee_deg=float(row["knee"]), ankle_ok=bool(row["ankle_ok"]),
                    **user)
    return inp, score(inp)


ARM_HANG_TRUNK = 60.0       # gövde bundan fazla öne eğikse
ARM_HANG_VERT = 20.0        # ve omuz→dirsek doğrultusu düşey aşağıdan bu kadar az sapıyorsa: kol yerçekimiyle sarkıyor


def arm_hanging(lm, meta, idx, trunk_cal):
    """REBA üst kol −1 düzeltmesi (yerçekimi yardımlı / öne eğilmiş, kol sarkıyor) için program önerisi.
    Koşul: kalibre gövde > 60° VE dirsek omuzun altında VE omuz→dirsek düşeyden < 20° sapıyor (görüntü düzleminde).
    Omuz/dirsek güveni 0,5'in altındaysa öneri yok. Döner: (öneri: bool, düşeyden sapma derece veya NaN)."""
    side = meta["side"]
    p = landmarks_array(lm)[int(idx)]
    sh, el = p[LANDMARK_NAMES.index(f"{side}_shoulder")], p[LANDMARK_NAMES.index(f"{side}_elbow")]
    if min(sh[2], el[2]) < VIS_THR or not np.isfinite(trunk_cal):
        return False, float("nan")
    dx, dy = el[0] - sh[0], el[1] - sh[1]            # görüntüde y aşağı doğru artar
    from_vert = float(np.degrees(np.arctan2(abs(dx), dy)))
    return bool(trunk_cal > ARM_HANG_TRUNK and dy > 0 and from_vert < ARM_HANG_VERT), from_vert


def risky_frames(series, offset, n=4, min_sep_s=1.5):
    """Varsayılan kullanıcı girdileriyle (boyun 1, bilek 1, yük 0 ...) her karenin REBA puanı hesaplanır.
    Sıralamada diz ek puanı TÜM karelerde 0 alınır: diz güvenilir ölçülemediği için seçimi etkilememeli
    (yoksa dizi ölçülemeyen kareler geri plana düşer). En yüksek puanlı, birbirinden en az min_sep_s uzak
    n kare seçilir (eşitlikte gövde açısı büyük olan). Döner: seçilen kare indeksleri (zaman sırasında)."""
    vals = []
    for i, r in series.iterrows():
        if not np.isfinite([r["trunk"], r["upper_arm"], r["elbow"]]).all():
            continue
        _, out = frame_reba(r, offset, {"knee_add_user": 0})
        vals.append((out["reba"], r["trunk"] - offset, i, r["t_sec"]))
    vals.sort(key=lambda v: (v[0], v[1]), reverse=True)
    chosen = []
    for _, _, i, t in vals:
        if all(abs(t - series.loc[j, "t_sec"]) >= min_sep_s for j in chosen):
            chosen.append(i)
        if len(chosen) == n:
            break
    return sorted(chosen)


# ---------------------------------------------------------------- görüntü
def read_frame(path, idx):
    """Videodan tek kare (BGR)."""
    cap = cv2.VideoCapture(str(path))
    cap.set(cv2.CAP_PROP_POS_FRAMES, int(idx))
    ok, img = cap.read()
    cap.release()
    if not ok:
        raise IOError(f"Kare okunamadı: {idx}")
    return img


FACE_IDX = list(range(0, 11))     # burun, gözler, kulaklar, ağız


def blur_faces(img_bgr, pts, thr=0.3):
    """Yüz noktalarını kapsayan bölgeyi bulanıklaştırır (sunum/gizlilik). pts: (33,3)."""
    ok = pts[FACE_IDX, 2] >= thr
    if not ok.any():
        return img_bgr
    xy = pts[FACE_IDX][ok, :2]
    h, w = img_bgr.shape[:2]
    cx, cy = xy.mean(axis=0)
    r = max(np.ptp(xy[:, 0]), np.ptp(xy[:, 1]), 0.05 * max(h, w)) * 1.1
    x0, x1 = int(max(0, cx - r)), int(min(w, cx + r))
    y0, y1 = int(max(0, cy - r)), int(min(h, cy + r))
    if x1 > x0 and y1 > y0:
        roi = img_bgr[y0:y1, x0:x1]
        k = max(31, (min(roi.shape[:2]) // 2) | 1)
        img_bgr[y0:y1, x0:x1] = cv2.GaussianBlur(roi, (k, k), 0)
    return img_bgr


def render_frame(path, lm, meta, idx, skeleton=True, blur=False):
    """Kare (RGB), istenirse iskelet ve yüz bulanıklaştırma ile."""
    img = read_frame(path, idx)
    pts = landmarks_array(lm)[int(idx)]
    if blur:
        blur_faces(img, pts)
    if skeleton and bool(lm["detected"].iloc[int(idx)]):
        draw_skeleton(img, pts, meta["side"])
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


# ---------------------------------------------------------------- dayanıklılık (tek kare)
def make_image_landmarker():
    opts = vision.PoseLandmarkerOptions(base_options=BaseOptions(model_asset_buffer=MODEL.read_bytes()),
                                        running_mode=vision.RunningMode.IMAGE, num_poses=1)
    return vision.PoseLandmarker.create_from_options(opts)


def detect_image(landmarker, rgb):
    """Tek kare poz kestirimi. Döner: (33,3) piksel + visibility, yoksa None."""
    res = landmarker.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)))
    if not res.pose_landmarks:
        return None
    h, w = rgb.shape[:2]
    return np.array([(p.x * w, p.y * h, p.visibility if p.visibility is not None else np.nan)
                     for p in res.pose_landmarks[0]])


def trunk_from_points(pts, side, facing_sign):
    """Tek kare gövde açısı ve gövde noktalarının en düşük visibility'si."""
    if pts is None:
        return float("nan"), float("nan")
    sh, hip = pts[LANDMARK_NAMES.index(f"{side}_shoulder")], pts[LANDMARK_NAMES.index(f"{side}_hip")]
    ang = float(trunk_angle(sh[None, :2], hip[None, :2], facing_sign)[0])
    return ang, float(min(sh[2], hip[2]))


def degrade(rgb, blur_sigma=0.0, gamma=1.0, noise_std=0.0, n_blocks=0, block_frac=0.15, fog=0.0, rain=None, seed=42):
    """Ön testteki (degradation_test.py) bozulmaların kaydırıcıyla ayarlanabilen sürümü (albumentations 2.x)."""
    ops = []
    if blur_sigma > 0:
        ops.append(A.GaussianBlur(sigma_limit=(blur_sigma, blur_sigma), p=1.0))
    if gamma > 1.0:
        g = int(round(gamma * 100))
        ops.append(A.RandomGamma(gamma_limit=(g, g), p=1.0))
    if noise_std > 0:
        ops.append(A.GaussNoise(std_range=(noise_std, noise_std), mean_range=(0, 0), p=1.0))
    if n_blocks > 0:
        ops.append(A.CoarseDropout(num_holes_range=(n_blocks, n_blocks), hole_height_range=(block_frac, block_frac),
                                   hole_width_range=(block_frac, block_frac), fill=0, p=1.0))
    if fog > 0:
        ops.append(A.RandomFog(fog_coef_range=(fog, fog), alpha_coef=min(0.4, 0.08 + 0.2 * fog), p=1.0))
    if rain:
        ops.append(A.RandomRain(rain_type=rain, p=1.0))
    if not ops:
        return rgb.copy()
    return A.Compose(ops, seed=seed)(image=rgb)["image"]


def silent_error(clean_deg, bad_deg, bad_vis):
    """Güven yüksekken (gövde noktaları vis >= 0,8) gövde açısı temizden 10°'den fazla saparsa True."""
    if not (np.isfinite(clean_deg) and np.isfinite(bad_deg) and np.isfinite(bad_vis)):
        return False
    return bad_vis >= HI_VIS and abs(bad_deg - clean_deg) > SILENT_DEV_DEG
