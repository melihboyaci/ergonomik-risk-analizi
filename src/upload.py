"""
upload.py - Kullanıcının yüklediği videoyu analize hazırlar. Streamlit'e bağımlı değildir.

  * probe          : süre, çözünürlük, fps, codec (OpenCV; açılamazsa ffmpeg çıktısından)
  * prepare        : HER yüklemeyi sabit kare hızlı (CFR) H.264'e çevirir; ayrıca uzun kenarı küçültür, ilk N saniyeyi
                     keser, fps'i sınırlar. Neden: çevrim ve standart süre "kare farkı / fps" ile hesaplanır, telefon
                     videoları ise değişken kare hızlı (VFR) olabilir. Yalnızca yüklenen videolara uygulanır;
                     hazır videolar (videos/) bugünkü gibi işlenir.
  * content_hash   : dosya içeriğinin SHA-1 özeti (önbellek anahtarı ve dosya adı)
  * assess         : poz çıkarımı sonrası kalite denetimi (kişi bulundu mu, güven oranı, yön)
  * SessionTemp    : oturuma özel geçici klasör; oturum bitince (ya da süreç kapanırken) silinir

ffmpeg yalnızca imageio-ffmpeg paketinden alınır (Windows, Linux ve Streamlit Cloud'da aynı yol).
Eşikler (30 s, 720 px, 30 fps, kalite oranları) Claude'un seçimidir.
"""
import hashlib
import re
import shutil
import subprocess
import tempfile
import time
import uuid
import weakref
from pathlib import Path

import cv2
import numpy as np

from common import VIS_THR

MAX_SECONDS = 30.0        # bundan uzun videoda uyarı + "ilk 30 saniye" seçeneği
MAX_SIDE = 720            # uzun kenar bundan büyükse küçültülür
MAX_FPS = 30.0            # yüklenen videonun sabit kare hızı en çok bu kadardır (60/120/240 fps kaynaklar 30'a indirilir)
UP_PREFIX = "up_"         # işlenmiş yüklemelerin dosya adı öneki: up_<hash>_<seçenek>.mp4
TEMP_ROOT = Path(tempfile.gettempdir()) / "ergo_uploads"


class UploadError(Exception):
    """Kullanıcıya olduğu gibi gösterilebilecek Türkçe hata iletisi taşır."""


# ---------------------------------------------------------------- ffmpeg
def ffmpeg_exe():
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as e:  # noqa: BLE001
        raise UploadError("Video dönüştürücü (ffmpeg) bulunamadı; bu videoyu şu an işleyemiyoruz. "
                          "Lütfen H.264 (mp4) bir video yükleyin.") from e


def _ffmpeg_info(path):
    """`ffmpeg -i` çıktısından (OpenCV'nin açamadığı videolar için) süre ve codec bilgisi."""
    r = subprocess.run([ffmpeg_exe(), "-hide_banner", "-i", str(path)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=60)
    txt = r.stderr
    d = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", txt)
    v = re.search(r"Video:\s*([A-Za-z0-9_]+)", txt)
    fps = re.search(r"([\d.]+)\s*fps", txt)
    dur = int(d[1]) * 3600 + int(d[2]) * 60 + float(d[3]) if d else float("nan")
    return {"codec": v[1] if v else "?", "duration_s": dur, "fps": float(fps[1]) if fps else float("nan"),
            "has_video": v is not None}


def _fourcc(cap):
    v = int(cap.get(cv2.CAP_PROP_FOURCC))
    s = "".join(chr((v >> (8 * i)) & 255) for i in range(4)).strip("\x00 ")
    return s.lower() if s.isprintable() else "?"


# ---------------------------------------------------------------- bilgi
def probe(path):
    """Döner: readable, duration_s, fps, width, height, codec, n_frames. readable=False: OpenCV ilk kareyi okuyamadı
    (ör. HEVC); bu durumda süre ve codec ffmpeg çıktısından alınır, çözünürlük bilinmez (0)."""
    cap = cv2.VideoCapture(str(path))
    info = {"readable": False, "duration_s": float("nan"), "fps": 0.0, "width": 0, "height": 0, "codec": "?", "n_frames": 0}
    try:
        if cap.isOpened():
            ok, frame = cap.read()
            if ok and frame is not None:
                fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
                n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
                info.update(readable=True, fps=float(fps), n_frames=n, codec=_fourcc(cap),
                            height=int(frame.shape[0]), width=int(frame.shape[1]),   # döndürme sonrası gerçek boyut
                            duration_s=(n / fps) if fps > 0 and n > 0 else float("nan"))
    finally:
        cap.release()
    if not info["readable"] or not np.isfinite(info["duration_s"]):
        try:
            f = _ffmpeg_info(path)
        except (UploadError, subprocess.SubprocessError, OSError):
            f = None
        if f and f["has_video"]:
            if not info["readable"]:
                info["codec"], info["fps"] = f["codec"], f["fps"] if np.isfinite(f["fps"]) else 0.0
            info["duration_s"] = f["duration_s"]
        elif not info["readable"]:
            raise UploadError("Dosya bir video gibi okunamadı. Telefonla çekilmiş mp4, mov, m4v ya da avi bir video yükleyin.")
    return info


def content_hash(path, n=16):
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(1 << 20), b""):
            h.update(blk)
    return h.hexdigest()[:n]


def make_key(raw_hash, max_seconds=None):
    """Önbellek anahtarı: içerik özeti + hazırlama ayarları (fps/boyut sınırı) + kesme. Ayarlar değişince eski önbellek
    yeni videoyla eşleşmesin diye ayarlar anahtarın içindedir."""
    return f"{UP_PREFIX}{raw_hash}_f{MAX_FPS:g}s{MAX_SIDE}" + (f"_{int(max_seconds)}s" if max_seconds else "")


def cache_key_for(path):
    """İşlenmiş yükleme dosyasının önbellek anahtarı (dosya adının gövdesi); hazır videolar için None."""
    stem = Path(path).stem
    return stem if stem.startswith(UP_PREFIX) else None


# ---------------------------------------------------------------- hazırlama
def plan(info, max_seconds=None):
    """Hangi işlemlerin gerektiğini söyler (arayüzde göstermek ve test için)."""
    long_side = max(info["width"], info["height"])
    return {"cfr": True,                                 # her yükleme sabit kare hızına çevrilir (VFR güvencesi)
            "convert": not info["readable"],
            "scale": (long_side > MAX_SIDE) if info["readable"] else True,   # okunamayan videoda boyut bilinmez: ffmpeg min() ile sınırlar
            "trim": bool(max_seconds) and np.isfinite(info["duration_s"]) and info["duration_s"] > max_seconds + 0.05,
            "fps": info["fps"] > MAX_FPS + 0.5}


def prepare(src, dst_dir, name_stem, info, max_seconds=None, force_convert=False):
    """src'yi analize hazır hâle getirip dst_dir/<name_stem>.mp4 olarak yazar. Her zaman yeniden kodlanır: sabit kare
    hızı (CFR) zaman hesabının doğruluğu için şart. Döner: (yol, yapılan işlemler listesi)."""
    dst_dir = Path(dst_dir)
    todo = plan(info, max_seconds)
    if force_convert:
        todo["convert"] = True
    dst = dst_dir / f"{name_stem}.mp4"
    long = MAX_SIDE
    vf = (f"scale=w='if(gt(iw,ih),min({long},trunc(iw/2)*2),-2)':h='if(gt(iw,ih),-2,min({long},trunc(ih/2)*2))'")
    cmd = [ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", "-i", str(src)]
    if todo["trim"]:
        cmd += ["-t", f"{max_seconds:g}"]
    cmd += ["-an", "-vf", vf, "-fps_mode", "cfr"]         # cfr: kare zaman damgalarına göre kopyalar/atar, süre korunur
    if info["fps"] > 0:                                   # sabit kare hızı (telefonlar değişken fps kaydedebilir)
        cmd += ["-r", f"{min(info['fps'], MAX_FPS):g}"]
    elif todo["fps"] or todo["convert"]:
        cmd += ["-r", "30"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dst)]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    except subprocess.TimeoutExpired as e:
        raise UploadError("Video dönüştürme çok uzun sürdü. Daha kısa bir video deneyin.") from e
    if r.returncode != 0 or not dst.exists() or dst.stat().st_size < 1000:
        raise UploadError("Video dönüştürülemedi; dosya bozuk ya da desteklenmeyen bir biçimde olabilir. "
                          "Telefonunuzun kamerasını 'En uyumlu' (H.264) biçime alıp yeniden çekin.")
    chk = probe(dst)
    if not chk["readable"]:
        raise UploadError("Dönüştürülen video açılamadı. Lütfen başka bir video deneyin.")
    return dst, [k for k, v in todo.items() if v]


# ---------------------------------------------------------------- kalite denetimi
def assess(lm, meta, series, duration_s):
    """Poz çıkarımı sonrası denetim. Döner: {"level": "ok"|"warn"|"fail", "messages": [...], metrikler}."""
    n = len(lm)
    det = float(lm["detected"].mean()) if n else 0.0
    trunk_ok = float((series["trunk_vis"] >= VIS_THR).mean()) if series is not None and len(series) else 0.0
    msgs, level = [], "ok"

    def bump(lv, text):
        nonlocal level
        msgs.append(text)
        if lv == "fail" or (lv == "warn" and level == "ok"):
            level = lv

    if det < 0.30 or trunk_ok < 0.30:
        bump("fail", "Videoda kişi algılanamadı ya da çok az karede görünüyor. Kişi tam yandan, tam boy ve kadrajda "
                     "tek başına olmalı; ışık yeterli olmalı. Yeniden çekmeyi deneyin.")
    else:
        if det < 0.80:
            bump("warn", f"Kişi karelerin yalnızca %{det * 100:.0f}'inde algılandı; çekim koşulu sağlanmıyor olabilir, "
                         "sonuçlara dikkatle bakın.")
        if trunk_ok < 0.70:
            bump("warn", f"Gövde noktaları karelerin %{(1 - trunk_ok) * 100:.0f}'inde düşük güvenle bulundu; "
                         "kişi kadrajdan taşmış ya da bir şey tarafından örtülmüş olabilir.")
        if not meta.get("reliable", True):
            bump("warn", "Kişinin baktığı yön güvenilir belirlenemedi; açıların işareti yanlış olabilir.")
        elif meta.get("foot_check_agrees") is False:
            bump("warn", "Ayak yönü ile bakış yönü çelişiyor; kişinin tam yandan görünmediği düşünülüyor.")
    if np.isfinite(duration_s) and duration_s < 3:
        bump("warn", "Video çok kısa (3 saniyeden az); tekrar bulma ve standart süre anlamlı olmayabilir.")
    return {"level": level, "messages": msgs, "detected": det, "trunk_ok": trunk_ok}


# ---------------------------------------------------------------- geçici dosyalar
def sweep_stale(max_age_h=6.0):
    """Eski oturumlardan kalmış (süreç beklenmedik kapandıysa) geçici klasörleri siler."""
    if not TEMP_ROOT.exists():
        return
    now = time.time()
    for d in TEMP_ROOT.iterdir():
        try:
            if d.is_dir() and now - d.stat().st_mtime > max_age_h * 3600:
                shutil.rmtree(d, ignore_errors=True)
        except OSError:
            pass


class SessionTemp:
    """Oturuma özel geçici klasör. Nesne çöpe gittiğinde (oturum kapanınca session_state silinir) ya da süreç
    kapanırken klasör silinir."""

    def __init__(self):
        TEMP_ROOT.mkdir(parents=True, exist_ok=True)
        self.dir = TEMP_ROOT / uuid.uuid4().hex[:12]
        self.dir.mkdir()
        self._fin = weakref.finalize(self, shutil.rmtree, str(self.dir), True)

    def cleanup(self):
        self._fin()
