"""
Ergonomik risk analizi — sade arayüz (Streamlit).

Başlatma:  .venv\\Scripts\\streamlit run app/app.py
Adımlar :  Açılış sayfası → 1 Video seç → 2 Duruşa bak → 3 Risk puanı → 4 İş süresi   (+ ayrı sayfa: Zor koşullar)
Adres   :  ?adim=giris|video|durus|risk|sure|zor&video=squat.mp4&kare=968   (ekran görüntüsü ve testler için;
           ayrıca kalibrasyon=..., aday=3..5, zor sayfası için sis/yagmur/karanlik/bulaniklik/gurultu/engel=Yok|Az|Orta|Çok)

Bu dosya YALNIZCA arayüzdür. Hesaplar src/ altındaki modüllerde: analysis (poz, açı, kalibrasyon), reba (puan),
standard_time (tekrar ve standart süre). Arayüzde teknik terim kullanılmaz; ayrıntılar (?) ipuçlarında ve kenar
çubuğundaki kapalı "Gelişmiş" bölümündedir.
"""
import json
import shutil
import sys
import time
from datetime import datetime
from html import escape
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "app"))

import analysis as an  # noqa: E402
import landing  # noqa: E402
import reba as rb  # noqa: E402
import upload  # noqa: E402
from common import VIDEO_EXTS, VIDEOS, VIS_THR  # noqa: E402
from pose_extract import draw_skeleton, landmarks_array  # noqa: E402
from standard_time import CycleParams, add_cycle_end, band_time_share, detect_cycles, standard_time  # noqa: E402

st.set_page_config(page_title="Ergonomik Risk Analizi", page_icon="🧍", layout="wide",
                   initial_sidebar_state="collapsed")

EXPORT = an.FINAL / "uygulama"

# ---------------------------------------------------------------- renk sistemi (her yerde aynı anlam)
# (ad, arka plan, yazı rengi)
LEVELS = {1: ("Düşük", "#2e9d5b", "#ffffff"), 2: ("Orta", "#f2c230", "#3b2f00"),
          3: ("Yüksek", "#ef7d1a", "#ffffff"), 4: ("Çok yüksek", "#d43d3d", "#ffffff")}
NA = ("Ölçülemedi", "#a3a8ad", "#ffffff")
BLUE = "#2563c9"

STEPS = {"video": "Video seç", "durus": "Duruşa bak", "risk": "Risk puanı", "sure": "İş süresi"}
PAGES = ["giris"] + list(STEPS) + ["zor"]
LEGACY = {"analiz": "durus", "reba": "risk", "zaman": "sure", "dayaniklilik": "zor"}
CAL_MODES = ["En sakin dik bölüm (otomatik)", "Ayrı dik duruş videosu", "İlk N saniye", "Elle aralık", "Kapalı"]
AMOUNT = ["Yok", "Az", "Orta", "Çok"]
HARD = {  # zor koşullar: kaydırıcı -> analysis.degrade parametresi (ön testteki bozulmalar)
    "sis": ("Sis", "fog", [0.0, 0.3, 0.6, 0.9]),
    "yagmur": ("Yağmur", "rain", [None, "drizzle", "heavy", "torrential"]),
    "karanlik": ("Karanlık", "gamma", [1.0, 2.0, 3.0, 4.5]),
    "bulaniklik": ("Bulanıklık", "blur_sigma", [0.0, 3.0, 6.0, 10.0]),
    "gurultu": ("Gürültü", "noise_std", [0.0, 0.1, 0.2, 0.35]),
    "engel": ("Engel", "n_blocks", [0, 2, 4, 8]),
}
RAIN_LEGACY = {"drizzle": "Az", "heavy": "Orta", "torrential": "Çok"}

CSS = """
<style>
html {zoom: 0.75;}   /* sayfa %75 boyutunda açılır (tarayıcı yakınlaştırması gerekmesin) */
[data-testid="stMain"], div:has(> [data-testid="stMain"]) {height: 100% !important;}   /* zoom altında 100vh ekranın %75'i kalıyordu: altta beyaz şerit */
#MainMenu, [data-testid="stAppDeployButton"], .stAppDeployButton, [data-testid="stToolbarActions"] {display:none !important;}
.block-container {padding-top: 4.2rem; padding-bottom: 2rem; max-width: 1680px;}
[data-testid="stSliderTickBarMin"], [data-testid="stSliderTickBarMax"] {display:none;}
[data-testid="stButtonGroup"] button {padding: .4rem 1rem; min-height: 2.6rem;}
[data-testid="stButtonGroup"] button p, .stButton button p {font-size: 1.08rem;}
[data-testid="stWidgetLabel"] p {font-size: 1.12rem; font-weight: 600;}
[data-testid="stNumberInput"] input {font-size: 1.25rem;}
.st-key-nav [data-testid="stButtonGroup"] > div {width: 100%;}
.st-key-nav button {flex: 1; min-height: 3.3rem;}
.st-key-nav button p {font-size: 1.4rem !important; font-weight: 700;}
.st-key-anabtn button {min-height: 3.3rem;} .st-key-anabtn button p {font-size: 1.25rem !important; font-weight: 700;}
.st-key-zorbtn button {min-height: 3.3rem;} .st-key-zorbtn button p {font-size: 1.25rem !important; font-weight: 700;}
.st-key-pos [data-testid="stSliderThumbValue"] {display: none;}
.lead {font-size: 1.45rem; line-height: 1.35; margin: .2rem 0 .9rem 0; color: #1f2328;}
.lead b {color: #0b3d91;}
.legend {display:flex; gap:.4rem; flex-wrap:nowrap; justify-content:flex-end; margin:.3rem 0 .2rem 0;}
.legend .lg {font-size:.95rem; color:#3c4148; font-weight:600; align-self:center;}
.chip {padding:.2rem .6rem; border-radius:999px; font-weight:600; font-size:.95rem; white-space:nowrap;}
.card {border-radius:14px; padding:.9rem 1.1rem; background:#f7f8fa; border-left:12px solid; min-height: 11.5rem;}
.card .t {font-size:1.15rem; color:#3c4148; font-weight:600;}
.card .v {font-size:3.1rem; font-weight:800; line-height:1.1; color:#111;}
.card .d {font-size:1.05rem; color:#3c4148; margin-top:.35rem;}
.card .b {display:inline-block; padding:.12rem .65rem; border-radius:999px; font-weight:700; font-size:1rem;}
.tip {display:inline-block; width:1.25rem; height:1.25rem; border-radius:50%; border:1.5px solid #8b9198;
      color:#6b7178; font-size:.8rem; text-align:center; line-height:1.1rem; cursor:help; margin-left:.3rem;}
.strip {position:relative; height:46px; display:flex; border-radius:8px; overflow:visible; margin-top:1.4rem;}
.strip .seg {height:100%;}
.strip .seg:first-child {border-radius:8px 0 0 8px;} .strip .seg:last-child {border-radius:0 8px 8px 0;}
.strip .mark {position:absolute; top:-10px; bottom:-10px; width:4px; background:#111; border-radius:2px;}
.strip .mark:after {content:"▼"; position:absolute; top:-22px; left:-7px; font-size:16px; color:#111;}
.strip .box {position:absolute; top:-6px; bottom:-6px; border:3px solid #0b3d91; border-radius:8px;}
.strip .box.part {border-style:dashed; border-color:#6b7178;}
.strip .box.part span {background:#6b7178; white-space:nowrap;}
.strip .box span {position:absolute; top:-1.75rem; left:50%; transform:translateX(-50%); background:#0b3d91;
                  color:#fff; font-weight:700; border-radius:999px; padding:0 .55rem; font-size:.95rem;}
.ends {display:flex; justify-content:space-between; color:#6b7178; font-size:.95rem; margin-top:.25rem;}
.big {border-radius:16px; padding:1.1rem 1.4rem; margin:.4rem 0 .6rem 0;}
.big .l1 {font-size:2.5rem; font-weight:800; line-height:1.15;}
.big .l2 {font-size:1.35rem; font-weight:600; margin-top:.2rem;}
.say {font-size:1.35rem; margin:.8rem 0;}
.sub {font-size:1.15rem; font-weight:700; margin:.3rem 0 .4rem 0;}
.chk {margin:.1rem 0 .6rem 0; padding-left:1.2rem; font-size:1.05rem; color:#3c4148;} .chk li {margin:.1rem 0;}
/* telefon genişliği: yakınlaştırma yok, sütunlar alt alta, taşma yok */
@media (max-width: 700px) {
  html {zoom: 1;}
  .block-container {padding: 3.4rem .7rem 1.5rem .7rem;}
  .lead {font-size: 1.15rem;} .say {font-size: 1.1rem !important;}
  .big .l1 {font-size: 1.7rem;} .big .l2 {font-size: 1.05rem;}
  .card {min-height: 0;} .card .v {font-size: 2.2rem;}
  .legend {flex-wrap: wrap; justify-content: flex-start;}
  .chip {white-space: normal;}
  .st-key-nav button p {font-size: 1rem !important;}
  .st-key-nav button {min-height: 2.6rem; flex: 1 1 46% !important;}
  .st-key-nav [data-testid="stButtonGroup"], .st-key-nav [data-testid="stButtonGroup"] > div {flex-wrap: wrap !important; gap: .35rem; width: 100%;}
  [data-testid="stHorizontalBlock"] {flex-wrap: wrap !important; gap: .6rem !important;}
  [data-testid="stColumn"] {min-width: 100% !important; flex: 1 1 100% !important;}
  [data-testid="stImage"] img, [data-testid="stImage"] {max-width: 100% !important; height: auto;}
  [data-testid="stDataFrame"], [data-testid="stTable"], [data-testid="stPyplotRootElement"] {max-width: 100%; overflow-x: auto;}
  .strip {margin-top: 1.8rem;}
}
</style>
"""


# ---------------------------------------------------------------- yardımcılar
def tr(x, d=1):
    """Türkçe ondalık: 6.2 -> '6,2'."""
    return f"{x:.{d}f}".replace(".", ",")


def tip(text):
    return f'<span class="tip" title="{escape(text)}">?</span>'


def chip(level, text=None):
    name, bg, fg = LEVELS.get(level, NA)
    return f'<span class="chip" style="background:{bg};color:{fg}">{text or name}</span>'


REBA_RANGES = {1: "1–3", 2: "4–7", 3: "8–10", 4: "11–15"}


def legend(reba=False):
    """İki ayrı ölçek: madde puanı (bel, kol, diz kartları ve zaman şeridi) ve — yalnızca risk ekranında — REBA toplamı.
    Risk kelimeleri yalnızca REBA toplamı ölçeğinde ve sonuç kartında geçer."""
    rows = ['<div class="legend"><span class="lg">Madde puanı:</span>'
            + "".join(chip(k, f"puan {k}") for k in LEVELS) + "</div>"]
    if reba:
        rows.append('<div class="legend"><span class="lg">REBA toplamı:</span>'
                    + "".join(chip(k, f"{REBA_RANGES[k]} {LEVELS[k][0]}") for k in LEVELS) + "</div>")
    st.markdown("".join(rows), unsafe_allow_html=True)


def lead(text):
    st.markdown(f'<div class="lead"><b>Bu ekranda:</b> {text}</div>', unsafe_allow_html=True)


def reba_level(total):
    """REBA toplamı -> renk düzeyi. 1-3 düşük (ihmal edilebilir + düşük), 4-7 orta, 8-10 yüksek, 11-15 çok yüksek."""
    return 1 if total <= 3 else 2 if total <= 7 else 3 if total <= 10 else 4


def trunk_level(a):
    return None if not np.isfinite(a) else min(4, rb.trunk_score(a))


def arm_level(a):
    return None if not np.isfinite(a) else min(4, rb.upper_arm_score(a))


# Kartlardaki etiketler REBA MADDE puanını adlandırır (risk kelimesi değil). Kol açısı gövdeye göredir.
TRUNK_LABEL = {1: "Dik", 2: "Hafif eğik", 3: "Eğik", 4: "Çok eğik"}
ARM_LABEL = {1: "Gövdeye yakın", 2: "Hafif açık", 3: "Açık", 4: "Çok açık"}


KNEE_WORDS = {0: "Düz", 1: "Biraz bükülü", 2: "Çok bükülü"}


def card(title, value, score, label, help_text):
    """Madde kartı: açı, madde etiketi (renk = madde puanı) ve "puan X/4". value None -> ölçülemedi (gri)."""
    _, bg, fg = LEVELS.get(score, NA)
    if value is None:
        body, bg = f'<div class="v">&nbsp;</div><div class="d">{label}</div>', NA[1]
    else:
        body = (f'<div class="v">{value}</div><span class="b" style="background:{bg};color:{fg}">{label}</span>'
                f'<div class="d">puan {score}/4</div>')
    return f'<div class="card" style="border-left-color:{bg}"><div class="t">{title}{tip(help_text)}</div>{body}</div>'


EKSIK = "eksik çevrim"     # son tekrar: sonraki başlangıç yok, ortalamaya ve standart süreye girmez


def strip_html(levels, marker=None, boxes=()):
    """Yatay zaman şeridi: her an risk renginde (0 = ölçülemedi, gri). marker: 0-1 konum; boxes: [(0-1, 0-1, etiket)]."""
    levels = np.asarray(levels)
    n = len(levels)
    segs, start = [], 0
    for i in range(1, n + 1):
        if i == n or levels[i] != levels[start]:
            bg = LEVELS.get(int(levels[start]), NA)[1]
            segs.append(f'<div class="seg" style="flex:{i - start};background:{bg}"></div>')
            start = i
    extra = "".join(f'<div class="box{" part" if lab == EKSIK else ""}" '
                    f'style="left:{a * 100:.2f}%;width:{(b - a) * 100:.2f}%"><span>{lab}</span></div>'
                    for a, b, lab in boxes)
    if marker is not None:
        extra += f'<div class="mark" style="left:calc({marker * 100:.2f}% - 2px)"></div>'
    return (f'<div class="strip">{"".join(segs)}{extra}</div>'
            '<div class="ends"><span>Videonun başı</span><span>Videonun sonu</span></div>')


def video_list():
    """Hazır videolar (videos/) + bu oturumda yüklenen, işlenmiş videolar (geçici klasörde)."""
    vids = []
    if VIDEOS.exists():
        vids += [p for p in VIDEOS.iterdir() if p.suffix.lower() in VIDEO_EXTS]
    vids += [Path(v["path"]) for v in ss.get("up_files", {}).values() if Path(v["path"]).exists()]
    return sorted(vids, key=lambda p: p.name.lower())


def vlabel(p):
    """Düğmede görünen ad: yüklenen videolarda kullanıcının dosya adı, hazırlarda dosya adı."""
    return ss.get("up_files", {}).get(p.name, {}).get("label", p.stem)


# ---------------------------------------------------------------- önbellekli yükleme ve çizim
@st.cache_data(show_spinner=False)
def load_video(path_str, mtime):
    lm, meta, source = an.load_or_extract(path_str, cache_key=upload.cache_key_for(path_str))   # hazır videolarda None
    return lm, meta, source, an.compute_series(lm, meta)


@st.cache_resource(show_spinner=False)
def image_landmarker():
    return an.make_image_landmarker()


@st.cache_data(show_spinner=False)
def person_box(path_str, mtime):
    """Kişiyi içine alan sabit kırpma kutusu (tüm videodaki noktalar, %1-99 dilimleri + pay)."""
    lm, meta, _, _ = load_video(path_str, mtime)
    pts = landmarks_array(lm)
    ok = pts[:, :, 2] >= VIS_THR
    x, y = pts[:, :, 0][ok], pts[:, :, 1][ok]
    W, H = int(meta.get("width") or 0), int(meta.get("height") or 0)
    if not W or not H:
        H, W = an.read_frame(path_str, 0).shape[:2]
    if len(x) < 10:
        return 0, 0, W, H
    x0, x1 = np.percentile(x, [1, 99])
    y0, y1 = np.percentile(y, [1, 99])
    m = 0.08 * (y1 - y0)
    x0, x1, y0, y1 = x0 - 2 * m, x1 + 2 * m, y0 - 1.5 * m, y1 + m
    w_need = 0.62 * (y1 - y0)                     # en az 0,62 en/boy oranı (çok dar görünmesin)
    if x1 - x0 < w_need:
        c = (x0 + x1) / 2
        x0, x1 = c - w_need / 2, c + w_need / 2
    return int(max(0, x0)), int(max(0, y0)), int(min(W, x1)), int(min(H, y1))


def _fit(img_bgr, pts, box, height):
    x0, y0, x1, y1 = box
    crop = img_bgr[y0:y1, x0:x1]
    s = height / crop.shape[0]
    out = cv2.resize(crop, (max(1, int(crop.shape[1] * s)), height), interpolation=cv2.INTER_AREA)
    p = None
    if pts is not None:
        p = pts.copy()
        p[:, 0], p[:, 1] = (p[:, 0] - x0) * s, (p[:, 1] - y0) * s
    return out, p


def _paint(img_bgr, p, side, blur, level, detected=True):
    """Yüz bulanıklaştırma + iskelet + gövde çizgisi o anki risk renginde."""
    if p is None or not detected:
        return img_bgr
    if blur:
        an.blur_faces(img_bgr, p)
    draw_skeleton(img_bgr, p, side)
    sh, hip = p[an.LANDMARK_NAMES.index(f"{side}_shoulder")], p[an.LANDMARK_NAMES.index(f"{side}_hip")]
    if min(sh[2], hip[2]) >= VIS_THR and level is not None:
        bgr = tuple(int(LEVELS[level][1][i:i + 2], 16) for i in (5, 3, 1))
        a, b = tuple(int(v) for v in hip[:2]), tuple(int(v) for v in sh[:2])
        cv2.line(img_bgr, a, b, (255, 255, 255), 15, cv2.LINE_AA)
        cv2.line(img_bgr, a, b, bgr, 10, cv2.LINE_AA)
    return img_bgr


@st.cache_data(show_spinner=False, max_entries=400)
def frame_view(path_str, mtime, idx, blur, level, height=560):
    lm, meta, _, _ = load_video(path_str, mtime)
    img = an.read_frame(path_str, idx)
    pts = landmarks_array(lm)[int(idx)]
    out, p = _fit(img, pts, person_box(path_str, mtime), height)
    _paint(out, p, meta["side"], blur, level, bool(lm["detected"].iloc[int(idx)]))
    return out[:, :, ::-1]


@st.cache_data(show_spinner=False)
def thumbnail(path_str, mtime, blur):
    """Video listesi için ortadaki kare (yüz bulanık), 3:4 kutuya sığdırılmış."""
    cap = cv2.VideoCapture(path_str)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.set(cv2.CAP_PROP_POS_FRAMES, max(0, n // 2))
    ok, img = cap.read()
    cap.release()
    if not ok:
        return np.full((400, 300, 3), 235, np.uint8)
    if blur:
        pts = an.detect_image(image_landmarker(), img[:, :, ::-1].copy())
        if pts is not None:
            an.blur_faces(img, pts)
    H, W = 400, 300
    s = min(W / img.shape[1], H / img.shape[0])
    small = cv2.resize(img, (int(img.shape[1] * s), int(img.shape[0] * s)), interpolation=cv2.INTER_AREA)
    canvas = np.full((H, W, 3), 240, np.uint8)
    y, x = (H - small.shape[0]) // 2, (W - small.shape[1]) // 2
    canvas[y:y + small.shape[0], x:x + small.shape[1]] = small
    return canvas[:, :, ::-1]


# ---------------------------------------------------------------- durum (sayfalar arası korunur)
ss = st.session_state
qp = st.query_params
if "init" not in ss:
    ss.init = True
    ss.adim = qp.get("adim") if qp.get("adim") in PAGES else LEGACY.get(qp.get("sekme"), "giris")
    ss.video = qp.get("video")
    ss.qp_kare = int(qp["kare"]) if str(qp.get("kare", "")).isdigit() else None
    if qp.get("kalibrasyon") in CAL_MODES:
        ss.w_kal = qp["kalibrasyon"]
    if str(qp.get("aday", "")).isdigit():
        ss.w_aday = min(5, max(3, int(qp["aday"])))
    if qp.get("rain") in RAIN_LEGACY:
        ss.w_z_yagmur = RAIN_LEGACY[qp["rain"]]
    for k in HARD:
        if qp.get(k) in AMOUNT:
            ss[f"w_z_{k}"] = qp[k]
# Streamlit, o çalıştırmada çizilmeyen bileşenlerin durumunu siler; "w_" anahtarlarını sayfa değişince de koru.
for k in [k for k in ss.keys() if str(k).startswith("w_")]:
    ss[k] = ss[k]


@st.cache_resource(show_spinner=False)
def _sweep_once():
    upload.sweep_stale()      # önceki oturumlardan kalmış geçici dosyalar (süreç başına bir kez)
    return True


_sweep_once()
if "tmp" not in ss:
    ss.tmp = upload.SessionTemp()     # oturum kapanınca (nesne silinince) klasör de silinir
    ss.up_files, ss.up_seen, ss.up_pending, ss.up_log = {}, set(), None, []


def go(step):
    ss.adim = step


def pick_video(name):
    if ss.get("video") != name:
        ss.video = name
        for k in [k for k in ss.keys() if str(k).startswith(("w_q", "w_t", "cyc_", "t_start", "w_secili"))]:
            del ss[k]
        ss.qp_kare = None
        ss.playing = False


st.markdown(CSS, unsafe_allow_html=True)

if ss.adim == "giris":
    qp["adim"] = "giris"
    landing.render(LEVELS, on_start=lambda: go("video"))
    st.stop()

# ---------------------------------------------------------------- kenar çubuğu: kapalı "Gelişmiş" bölümü
adv = st.sidebar.expander("Gelişmiş", expanded=False)
with adv:
    ss.setdefault("w_blur", True)
    blur = st.checkbox("Yüzleri bulanıklaştır", key="w_blur", help="Sunum ve gizlilik için")

# ---------------------------------------------------------------- üst bölüm: adım göstergesi
ss["nav"] = ss.adim if ss.adim in STEPS else None
top_h, top_l, top_r = st.columns([1.15, 4, 1.15], vertical_alignment="center")
with top_h:
    st.button("Ana sayfa", icon="🏠", width="stretch", key="anabtn", on_click=go, args=("giris",),
              help="Açılış sayfasına dön")
with top_l:
    st.segmented_control("Adımlar", list(STEPS), key="nav", label_visibility="collapsed", width="stretch",
                         format_func=lambda k: f"{list(STEPS).index(k) + 1}  {STEPS[k]}",
                         on_change=lambda: go(ss.nav) if ss.nav else None)
with top_r:
    st.button("Zor koşullar", icon="🌧️", width="stretch", key="zorbtn", type="primary" if ss.adim == "zor" else "secondary",
              on_click=go, args=("zor",), help="Ayrı sayfa: görüntü kötüleşince program ne yapıyor?")

vids = video_list()
names = [p.name for p in vids]
if ss.get("video") not in names:
    ss.video = None
qp.update({"adim": ss.adim, **({"video": ss.video} if ss.video else {})})


def next_button(step, text):
    st.button(f"İleri: {text}  →", type="primary", on_click=go, args=(step,))


def run_upload(name, raw, info, max_seconds):
    """Yüklenen videoyu hazırlar (dönüştür/küçült/kes), poz çıkarımı yapar, kalitesini denetler ve listeye ekler.
    Hiçbir durumda istisna dışarı çıkmaz; sonuç ss.up_log'a yazılır."""
    tmp = ss.tmp.dir
    label = Path(name).stem[:24] + (" (ilk 30 s)" if max_seconds else "")
    bar = st.progress(0.0, text="Video hazırlanıyor…")
    result, path, t0 = {"label": label, "level": "fail", "messages": []}, None, time.time()
    try:
        key = upload.make_key(upload.content_hash(raw), max_seconds)
        path, done = upload.prepare(raw, tmp, key, info, max_seconds)
        t1 = time.time()

        def on_frame(i, total):
            if i % 5 == 0 or i >= total:
                frac = min(i / total, 1.0)
                left = (time.time() - t1) / max(frac, 1e-3) * (1 - frac)
                bar.progress(frac, text=f"Poz çıkarılıyor: {i}/{total} kare · kalan yaklaşık {left:.0f} sn")

        bar.progress(0.0, text="Poz çıkarılıyor…")
        lm_, meta_, _ = an.load_or_extract(path, on_frame=on_frame, cache_key=key)
        n_vid = upload.probe(path)["n_frames"]
        if n_vid and abs(len(lm_) - n_vid) > 2:       # önbellek bu videoyla uyuşmuyor (ör. eski ayarlarla üretilmiş): yeniden çıkar
            shutil.rmtree(an.CACHE / key, ignore_errors=True)
            lm_, meta_, _ = an.load_or_extract(path, on_frame=on_frame, cache_key=key)
        series_ = an.compute_series(lm_, meta_) if float(lm_["detected"].mean()) >= 0.30 else None
        dur = upload.probe(path)["duration_s"]
        q = upload.assess(lm_, meta_, series_, dur)
        lv = "fail" if q["level"] == "fail" else "warn"
        msgs = [(lv, m) for m in q["messages"]]
        if q["level"] != "fail":
            _, _, win, _ = an.calibration_auto(series_, fps=float(meta_["fps"]))
            if win is None:
                msgs.append(("info", "Videoda kişinin dik durduğu sakin bir an bulunamadı; dik duruş referansı alınamadı, açılar "
                                     "düzeltilmeden gösterilecek. Çekimin başında 1–2 saniye dik durmanız sonucu iyileştirir."))
        result.update(level=q["level"], messages=msgs, duration=dur, n_frames=len(lm_), secs=time.time() - t0, did=done)
    except upload.UploadError as e:
        result["messages"] = [("fail", str(e))]
    except Exception as e:  # noqa: BLE001 — uygulama çökmesin
        result["messages"] = [("fail", "Video işlenirken beklenmeyen bir sorun oluştu. Başka bir video ya da H.264 (mp4) biçimi "
                                       f"deneyin. (Ayrıntı: {type(e).__name__})")]
    finally:
        bar.empty()            # işlem kullanıcı dokunuşuyla yarıda kesilirse ham dosya KALIR; sonraki çalıştırma yeniden başlar
    Path(raw).unlink(missing_ok=True)
    if result["level"] == "fail":
        if path is not None:
            Path(path).unlink(missing_ok=True)
    else:
        ss.up_files[Path(path).name] = {"path": str(path), "label": label, "level": result["level"], "messages": result["messages"]}
        pick_video(Path(path).name)
    ss.up_log = [result]


def upload_section():
    """'Kendi videonu yükle': çekim kontrol listesi + yükleyici + ilerleme + uyarılar (telefondan galeri/kamera da olur)."""
    with st.container(border=True):
        st.markdown('<div class="sub">Kendi videonu yükle</div>', unsafe_allow_html=True)
        st.markdown('<ul class="chk"><li>Telefon <b>sabit</b> (sehpa ya da bir yere dayalı)</li>'
                    '<li>Kişi <b>tam yandan</b> ve <b>baştan ayağa</b> görünüyor</li>'
                    '<li>Kadrajda <b>yalnızca bir kişi</b> var</li>'
                    '<li>Işık yeterli, arka plan sade</li>'
                    '<li>Süre <b>10–20 saniye</b>, birkaç tekrar ve başta kısa bir dik duruş</li></ul>', unsafe_allow_html=True)
        uf = st.file_uploader("Video seç ya da çek", type=[e.strip(".") for e in VIDEO_EXTS], key="up_file",
                              help="Telefonda galeriden seçebilir ya da kamerayla çekebilirsiniz. En çok 200 MB.")
        pend = ss.up_pending
        if uf is None:
            if pend:
                Path(pend["raw"]).unlink(missing_ok=True)
            ss.up_pending = None
        elif uf.file_id not in ss.up_seen:
            if pend is None or pend["fid"] != uf.file_id or not Path(pend["raw"]).exists():
                raw = ss.tmp.dir / f"ham_{uf.file_id}{Path(uf.name).suffix.lower()}"
                raw.write_bytes(uf.getbuffer())
                try:
                    pend = ss.up_pending = {"fid": uf.file_id, "raw": str(raw), "name": uf.name, "info": upload.probe(raw)}
                except upload.UploadError as e:
                    raw.unlink(missing_ok=True)
                    ss.up_seen.add(uf.file_id)
                    ss.up_log = [{"label": uf.name, "level": "fail", "messages": [("fail", str(e))]}]
                    st.rerun()
            info = pend["info"]
            long = bool(np.isfinite(info["duration_s"]) and info["duration_s"] > upload.MAX_SECONDS)
            max_s = None
            if long:
                st.warning(f"Video {info['duration_s']:.0f} saniye; 30 saniyeden uzun videolar yavaş işlenir.")
                full = st.radio("Ne yapalım?", ["Yalnızca ilk 30 saniyeyi işle (önerilir)", "Tamamını işle (yavaş olabilir)"],
                                key="w_up_secim")
                max_s = upload.MAX_SECONDS if full.startswith("Yalnızca") else None
            if not long or st.button("Analizi başlat", type="primary", key="up_go"):
                run_upload(pend["name"], pend["raw"], info, max_s)
                ss.up_seen.add(uf.file_id)
                ss.up_pending = None
                st.rerun()
        for r in ss.up_log[-1:]:
            if r["level"] == "fail":
                for _, m in r["messages"]:
                    st.error(m)
            else:
                st.success(f"Hazır: {r['label']} · {r['duration']:.0f} sn · {r['n_frames']} kare · işleme {r['secs']:.0f} sn. "
                           "Aşağıdan 'İleri' ile devam edin.")
                for lv, m in r["messages"]:
                    (st.warning if lv == "warn" else st.info)(m)


# ================================================================ 1 · VİDEO SEÇ
if ss.adim == "video":
    lead("Analiz edilecek videoyu seçin ya da kendi videonuzu yükleyin. <b>Kişi yandan ve tam boy çekilmiş olmalı.</b>")
    upload_section()
    vids = video_list()
    names = [p.name for p in vids]
    if ss.get("video") not in names:
        ss.video = None
    if not vids:
        st.info("Henüz video yok. Yukarıdan bir video yükleyin.")
        st.stop()
    per_row = 5
    for row in range(0, len(vids), per_row):
        cols = st.columns(per_row, gap="medium")
        for col, p in zip(cols, vids[row:row + per_row]):
            with col:
                st.image(thumbnail(str(p), p.stat().st_mtime, blur), width="stretch")
                chosen = ss.video == p.name
                st.button(("✓ " if chosen else "") + vlabel(p), key=f"pick_{p.name}", width="stretch",
                          type="primary" if chosen else "secondary", on_click=pick_video, args=(p.name,))
    if ss.video:
        next_button("durus", "Duruşa bak")
    st.stop()

# ---------------------------------------------------------------- video gerekli
if not ss.video:
    lead("Önce bir video seçin.")
    st.button("1  Video seç", type="primary", on_click=go, args=("video",))
    st.stop()

video_path = vids[names.index(ss.video)]
mtime = video_path.stat().st_mtime
with st.spinner("Video hazırlanıyor (ilk açılışta birkaç dakika sürebilir)..."):
    lm, meta, source, series = load_video(str(video_path), mtime)
fps = float(meta["fps"])
n_frames = len(series)
dur = float(series["t_sec"].iloc[-1])

# ---------------------------------------------------------------- Gelişmiş: dik duruş referansı (kalibrasyon) ve eşikler
with adv:
    st.markdown("**Dik duruş referansı (kalibrasyon)**")
    ss.setdefault("w_kal", CAL_MODES[0])
    cal_mode = st.selectbox("Yöntem", CAL_MODES, key="w_kal",
                            help="Kişinin dik dururken kamerada görünen bel açısı her açıdan çıkarılır.")
    offset, cal_note, cal_warn, cal_found = 0.0, "kapalı", None, True
    if cal_mode == CAL_MODES[0]:
        offset, sd, win, cal_warn = an.calibration_auto(series, fps=fps)
        cal_found = win is not None
        cal_note = f"en sakin dik bölüm {tr(win[0])}–{tr(win[1])} s" if win else "bulunamadı"
    elif cal_mode == CAL_MODES[1]:
        others = [p for p in vids if p != video_path]
        if others:
            onames = [p.name for p in others]
            ss.setdefault("w_kal_ref", "standing.mp4" if "standing.mp4" in onames else onames[0])
            ref = others[onames.index(st.selectbox("Dik duruş videosu", onames, key="w_kal_ref"))]
            _, _, _, ref_s = load_video(str(ref), ref.stat().st_mtime)
            offset, cal_note = float(ref_s["trunk"].mean()), f"{ref.name} ortalaması"
            if ref_s["trunk"].std() > 3:
                cal_warn = f"{ref.name} sabit bir dik duruş gibi görünmüyor."
        else:
            cal_warn = "Başka video yok."
    elif cal_mode == CAL_MODES[2]:
        ss.setdefault("w_kal_n", 3.0)
        n_s = st.slider("N (s)", 1.0, 10.0, step=0.5, key="w_kal_n")
        offset, _, cal_warn = an.calibration_from_range(series, 0, n_s)
        cal_note = f"ilk {tr(n_s)} s ortalaması"
    elif cal_mode == CAL_MODES[3]:
        ss.setdefault("w_kal_ar", (0.0, min(3.0, dur)))
        t0, t1 = st.slider("Aralık (s)", 0.0, dur, step=0.1, key="w_kal_ar")
        offset, _, cal_warn = an.calibration_from_range(series, t0, t1)
        cal_note = f"{tr(t0)}–{tr(t1)} s ortalaması"
    st.caption(f"Çıkarılan açı: {offset:+.1f}° ({cal_note})")
    if cal_warn:
        st.warning(cal_warn)

    st.markdown("**Riskli an seçimi**")
    ss.setdefault("w_aday", 3)
    ss.setdefault("w_sep", 1.5)
    n_cand = st.slider("Aday an sayısı", 3, 5, key="w_aday")
    sep = st.slider("Adaylar arası en az süre (s)", 0.5, 5.0, step=0.5, key="w_sep")

    st.markdown("**Tekrar bulma eşikleri**")
    for k, v in (("w_c_prom", 15.0), ("w_c_min", 1.0), ("w_c_peak", 20.0), ("w_c_frac", 0.25)):
        ss.setdefault(k, v)
    cparams = (st.number_input("Belirginlik (°)", 5.0, 60.0, step=1.0, key="w_c_prom"),
               st.number_input("Tepeler arası en az (s)", 0.3, 10.0, step=0.1, key="w_c_min"),
               st.number_input("Tepe en az (°)", 5.0, 90.0, step=1.0, key="w_c_peak"),
               st.number_input("Başlangıç/bitiş eşiği (oran)", 0.05, 0.9, step=0.05, key="w_c_frac"))
    st.caption(f"Video: {video_path.name} · {n_frames} kare · {tr(fps)} fps · kaynak: {source}")

trunk = (series["trunk"] - offset).to_numpy()
t_levels = np.array([trunk_level(a) or 0 for a in trunk])


def cal_notice():
    if not cal_found:
        st.info("Videoda kişinin dik durduğu sakin bir an bulunamadı; açılar düzeltilmeden gösteriliyor.")
    for lv, text in ss.get("up_files", {}).get(video_path.name, {}).get("messages", []):
        (st.warning if lv == "warn" else st.info)(text)


@st.cache_data(show_spinner=False)
def cached_cycles(path_str, mtime, offset, prom, min_s, min_peak, frac):
    _, meta_, _, s = load_video(path_str, mtime)
    return detect_cycles((s["trunk"] - offset).to_numpy(), meta_["fps"], CycleParams(prom, min_s, min_peak, frac))


@st.cache_data(show_spinner=False)
def candidates(path_str, mtime, offset, n, sep_s):
    """Programın seçtiği riskli anlar, en riskliden başlayarak (eşitlikte bel açısı büyük olan önce)."""
    _, _, _, s = load_video(path_str, mtime)
    picks = an.risky_frames(s, offset, n=n, min_sep_s=sep_s)
    score_of = {i: an.frame_reba(s.iloc[i], offset, {"knee_add_user": 0})[1]["reba"] for i in picks}
    return sorted(picks, key=lambda i: (score_of[i], s["trunk"].iloc[i]), reverse=True)


def arm_hang(i):
    """Üst kol −1 önerisi (öne eğilmiş, kol sarkıyor) — analysis.arm_hanging."""
    return an.arm_hanging(lm, meta, i, float(trunk[i]))


def export(kind, payload, tables):
    EXPORT.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base = EXPORT / f"{video_path.stem}_{stamp}"
    for name, df in tables.items():
        df.to_csv(f"{base}_{name}.csv", index=False, encoding="utf-8-sig")
    meta_out = {"video": video_path.name, "olusturma": stamp, "tur": kind,
                "kalibrasyon": {"yontem": cal_mode, "aciklama": cal_note, "ofset_deg": offset}, **payload}
    Path(f"{base}_ozet.json").write_text(json.dumps(meta_out, indent=2, ensure_ascii=False, default=str),
                                         encoding="utf-8")
    return base


def detail_plot(marker=None, cycles=None):
    fig, ax = plt.subplots(figsize=(11, 3.2))
    t = series["t_sec"]
    ax.plot(t, trunk, color="#ef7d1a", lw=1.8, label="bel eğimi")
    ax.plot(t, series["upper_arm"], color=BLUE, lw=1.2, alpha=0.7, label="kol yüksekliği")
    for y in (20, 60):
        ax.axhline(y, color="#8b9198", ls="--", lw=1)
    if cycles is not None:
        for r in add_cycle_end(cycles).itertuples():
            ax.axvspan(r.start_frame / fps, r.end_frame / fps, color=BLUE if r.tam else "#6b7178",
                       alpha=0.10 if r.tam else 0.22, lw=0)
    if marker is not None:
        ax.axvline(marker / fps, color="#111", lw=1.2)
    ax.set_xlabel("zaman (s)")
    ax.set_ylabel("açı (°)")
    ax.legend(loc="upper right", frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    ax.grid(axis="y", color="#e5e7eb", lw=0.6)
    fig.tight_layout()
    return fig


def lead_row(text, with_legend=True, reba=False):
    a, b = st.columns([2.2, 1.8] if reba else [2.8, 1.3], vertical_alignment="top")
    with a:
        lead(text)
    if with_legend:
        with b:
            legend(reba)


# ================================================================ 2 · DURUŞA BAK
if ss.adim == "durus":
    lead_row("Program kişinin iskeletini çıkarır; bel çizgisinin rengi o anki bel puanını gösterir.")
    cal_notice()
    if "w_t" not in ss:
        k0 = ss.qp_kare if ss.get("qp_kare") is not None else candidates(str(video_path), mtime, round(offset, 3), 3, 1.5)[0]
        ss.w_t = round(min(max(k0, 0), n_frames - 1) / fps, 2)

    @st.fragment(run_every=0.2 if ss.get("playing") else None)
    def durus_view():
        if ss.get("playing"):
            nxt = ss.w_t + 0.2
            if nxt >= dur:
                ss.playing = False
                ss.w_t = dur
                st.rerun()
            ss.w_t = round(nxt, 2)
        idx = int(min(round(ss.w_t * fps), n_frames - 1))
        r = series.iloc[idx]
        a = float(trunk[idx])
        left, right = st.columns([0.8, 2.1], gap="large")
        with left:
            st.image(frame_view(str(video_path), mtime, idx, blur, trunk_level(a), 600), width="content")
            b1, b2 = st.container(key="pos").columns([1.5, 2.6], vertical_alignment="center")
            if b1.button("⏸ Durdur" if ss.get("playing") else "▶ Oynat", width="stretch"):
                ss.playing = not ss.get("playing")
                st.rerun()
            b2.slider("Videoda konum", 0.0, dur, step=round(1 / fps, 4), key="w_t", label_visibility="collapsed",
                      format="%.1f s")
        with right:
            c = st.columns(3, gap="medium")
            if np.isfinite(a):
                c[0].markdown(card("Bel eğimi", f"{round(a)}°", trunk_level(a), TRUNK_LABEL[trunk_level(a)],
                                   "0° = dimdik. REBA bel puanı: 5°'ye kadar 1 (dik), 20°'ye kadar 2, 60°'ye kadar 3, "
                                   "60°'nin üstü 4."), unsafe_allow_html=True)
            else:
                c[0].markdown(card("Bel eğimi", None, None, "Bu karede bel ölçülemedi", "Kişi görünmüyor."),
                              unsafe_allow_html=True)
            ua = float(r["upper_arm"])
            if np.isfinite(ua):
                c[1].markdown(card("Kol yüksekliği", f"{round(ua)}°", arm_level(ua), ARM_LABEL[arm_level(ua)],
                                   "Üst kolun gövdeyle yaptığı açı; 0° = kol gövdeye paralel. REBA üst kol puanı: 20°'ye "
                                   "kadar 1, 45°'ye kadar 2, 90°'ye kadar 3, üstü 4. Kişi öne eğilip kol sarkıyorsa "
                                   "risk adımında −1 önerilir."), unsafe_allow_html=True)
            sugg = rb.knee_add_suggestion(float(r["knee"]), bool(r["ankle_ok"]))
            if sugg is None:
                c[2].markdown(card("Diz", None, None, "Bu karede diz ölçülemedi",
                                   "Ayak bileği görüntüde güvenilir seçilemediğinde program diz açısı vermez."),
                              unsafe_allow_html=True)
            else:
                c[2].markdown(card("Diz", f"{round(float(r['knee']))}°", sugg + 1, KNEE_WORDS[sugg],
                                   "0° = bacak düz. REBA bacak puanı (iki ayak üstünde): 30°'ye kadar 1, 30–60° arası 2, "
                                   "60°'nin üstü 3; tek ayak üstünde +1."),
                              unsafe_allow_html=True)
            st.markdown(strip_html(t_levels, marker=idx / max(1, n_frames - 1)), unsafe_allow_html=True)
            valid = np.isfinite(trunk)
            share = 100 * np.mean(trunk[valid] > 20) if valid.any() else 0
            st.markdown(f'<div class="say">Kişi bu videoda zamanının <b>%{share:.0f}</b> kadarını belini '
                        f"<b>20°'den fazla</b> eğerek geçirdi.</div>", unsafe_allow_html=True)

    durus_view()
    with st.expander("Ayrıntılı grafik"):
        idx = int(min(round(ss.w_t * fps), n_frames - 1))
        st.pyplot(detail_plot(marker=idx), clear_figure=True)
        r = series.iloc[idx]
        st.caption(f"Bu anda dirsek açısı {tr(float(r['elbow']), 0)}° (0° = kol düz; 60–100° arası en rahat). "
                   "Kesikli çizgiler bel için 20° ve 60° sınırları.")
    next_button("risk", "Risk puanı")

# ================================================================ 3 · RİSK PUANI
elif ss.adim == "risk":
    lead_row("Program en riskli anı seçti. Birkaç soruyu yanıtlayın; REBA risk puanı hemen hesaplanır.", reba=True)
    cal_notice()
    cands = candidates(str(video_path), mtime, round(offset, 3), n_cand, sep)
    if not cands:
        st.warning("Bu videoda puanlanacak an bulunamadı.")
        st.stop()
    ss.setdefault("t_start", time.time())
    if ss.get("w_secili") not in cands:
        ss.w_secili = cands[0]
    sel = ss.w_secili
    row = series.iloc[sel]

    left, right = st.columns([1, 1.55], gap="large")
    with left:
        st.markdown('<div class="sub">Program en riskli anı seçti</div>', unsafe_allow_html=True)
        st.image(frame_view(str(video_path), mtime, sel, blur, trunk_level(float(trunk[sel])), 500), width="content")
        tc = st.columns(len(cands))
        for k, (col, i) in enumerate(zip(tc, cands)):
            with col:
                st.image(frame_view(str(video_path), mtime, i, blur, trunk_level(float(trunk[i])), 140),
                         width="content")
                st.button(("✓ " if i == sel else "") + f"Aday {k + 1}", key=f"cand_{i}", width="stretch",
                          type="primary" if i == sel else "secondary", on_click=lambda i=i: ss.update(w_secili=i))

    with right:
        sugg = rb.knee_add_suggestion(float(row["knee"]), bool(row["ankle_ok"]))
        defaults = {"w_q_yuk": 0, "w_q_tutus": 0, "w_q_tekrar": False,
                    f"w_q_boyun_{sel}": False, f"w_q_bilek_{sel}": False}
        for k, v in defaults.items():
            ss.setdefault(k, v)
        if sugg is not None:
            ss.setdefault(f"w_q_diz_{sel}", sugg)
        hang, _ = arm_hang(sel)
        ss.setdefault(f"w_q_sark_{sel}", hang)
        yn = {False: "Hayır", True: "Evet"}
        q = st.columns([1.45, 1], gap="medium")
        with q[0]:
            st.segmented_control("Taşınan yük?", [0, 1, 2], key="w_q_yuk", required=True,
                                 format_func=["5 kg altı", "5–10 kg", "10 kg üstü"].__getitem__,
                                 help="Kişinin taşıdığı, ittiği ya da çektiği yükün ağırlığı.")
            st.segmented_control("Dizler bükülü mü?", [0, 1, 2], key=f"w_q_diz_{sel}", required=sugg is not None,
                                 format_func=lambda v: KNEE_WORDS[v] + ("  · program önerisi" if v == sugg else ""),
                                 help="Program dizi ölçebildiyse önerisini işaretler; görüntüye bakıp değiştirebilirsiniz.")
            if sugg is None:
                st.caption("Bu karede diz ölçülemedi; lütfen görüntüye bakıp siz seçin.")
            if hang or ss.get(f"w_q_sark_{sel}"):
                st.checkbox("Kişi öne eğilmiş, kol sarkıyor (−1)" + ("  · program önerisi" if hang else ""),
                            key=f"w_q_sark_{sel}",
                            help="REBA'da kol yerçekimiyle sarkıyorsa (ya da bir yere dayalıysa) üst kol puanından 1 "
                                 "düşülür. Program bunu bel 60°'den fazla eğikken dirsek omzun altında ve kol "
                                 "dikeye yakınsa önerir; işareti kaldırabilirsiniz.")
            st.segmented_control("Bilek bükük mü?", [False, True], key=f"w_q_bilek_{sel}", required=True, format_func=yn.get,
                                 help="Bilek 15°'den fazla bükükse 'Evet'.")
        with q[1]:
            st.segmented_control("Tutuş nasıl?", [0, 1, 2], key="w_q_tutus", required=True,
                                 format_func=["İyi", "Orta", "Kötü"].__getitem__,
                                 help="İyi: sağlam sap/tutamak. Orta: tutulabilir ama ideal değil. "
                                      "Kötü: tutamak yok, kaygan ya da elverişsiz.")
            st.segmented_control("Boyun öne eğik mi?", [False, True], key=f"w_q_boyun_{sel}", required=True, format_func=yn.get,
                                 help="Boyun 20°'den fazla öne eğik ya da geriye bükükse 'Evet'.")
            st.segmented_control("Hareket sık tekrarlanıyor mu?", [False, True], key="w_q_tekrar", required=True, format_func=yn.get,
                                 help="Aynı hareket dakikada 4 kereden fazla yapılıyorsa 'Evet'.")
        with st.expander("Diğer sorular (isteğe bağlı)"):
            e = st.columns(2)
            extra_q = [("trunk_twist", "Gövde dönük ya da yana eğik"), ("neck_twist", "Boyun dönük ya da yana eğik"),
                       ("upper_arm_abducted", "Kol yana açık"), ("shoulder_raised", "Omuz kalkık"),
                       ("arm_supported", "Kol bir yere dayalı"), ("wrist_twisted", "Bilek dönük ya da yana kırık"),
                       ("legs_unilateral", "Tek ayak üstünde / dengesiz"), ("load_shock", "Ani ya da sarsıntılı kuvvet"),
                       ("act_static", "Bir duruş 1 dakikadan uzun korunuyor"),
                       ("act_rapid", "Hızlı ve büyük duruş değişimi var")]
            extra = {k: e[j % 2].checkbox(lab, key=f"w_q_x_{k}_{sel}") for j, (k, lab) in enumerate(extra_q)}

        def answers(i):
            """i. aday için kullanıcı girdileri (görev soruları ortak, kare soruları o kareye ait)."""
            r_i = series.iloc[i]
            s_i = rb.knee_add_suggestion(float(r_i["knee"]), bool(r_i["ankle_ok"]))
            knee = ss.get(f"w_q_diz_{i}", s_i)
            x = {k: bool(ss.get(f"w_q_x_{k}_{i}", False)) for k, _ in extra_q}
            x["arm_supported"] = x["arm_supported"] or bool(ss.get(f"w_q_sark_{i}", arm_hang(i)[0]))
            return dict(load_kg=[0.0, 5.0, 11.0][ss.get("w_q_yuk") or 0], coupling=ss.get("w_q_tutus") or 0,
                        activity=int(bool(ss.get("w_q_tekrar"))) + x.pop("act_static") + x.pop("act_rapid"),
                        neck_over20=bool(ss.get(f"w_q_boyun_{i}")), wrist_over15=bool(ss.get(f"w_q_bilek_{i}")),
                        knee_add_user=knee, **x)

        user = answers(sel)
        if user["knee_add_user"] is None:
            st.markdown('<div class="big" style="background:#e9ecef;color:#3c4148"><div class="l2">'
                        "Puan için “Dizler bükülü mü?” sorusunu yanıtlayın.</div></div>", unsafe_allow_html=True)
        else:
            inp, out = an.frame_reba(row, offset, user)
            name, bg, fg = LEVELS[reba_level(out["reba"])]
            action = {"Gerekli değil": "Önlem gerekmez", "Gerekebilir": "Önlem gerekebilir", "Gerekli": "Önlem gerekli",
                      "Yakın zamanda gerekli": "Yakın zamanda önlem gerekli",
                      "Hemen gerekli": "Hemen önlem gerekli"}[out["action"]]
            st.markdown(f'<div class="big" style="background:{bg};color:{fg}"><div class="l1">REBA {out["reba"]} / 15'
                        f'</div><div class="l2">{out["risk_level"]} risk — {action}</div></div>',
                        unsafe_allow_html=True)
            for fl in out["flags"]:
                if fl.startswith("gövde sınıra"):
                    st.warning("Bel eğimi puan sınırına çok yakın; puan bir üst/alt seviyede olabilir.")
                elif fl.startswith("üst kol sınıra"):
                    st.warning("Kol yüksekliği puan sınırına çok yakın; puan bir üst/alt seviyede olabilir.")
            with st.expander("Puan nasıl hesaplandı? (ayrıntı)"):
                items = pd.DataFrame([
                    ("Bel (gövde)", f"{inp.trunk_deg:.0f}°", out["trunk"]),
                    ("Boyun", yn[inp.neck_over20], out["neck"]),
                    ("Bacaklar (diz eki dahil)", KNEE_WORDS[out["knee_add_used"]], out["legs"]),
                    ("→ Tablo A", "", out["table_a"]),
                    ("Yük", ["5 kg altı", "5–10 kg", "10 kg üstü"][ss.get("w_q_yuk") or 0], out["load"]),
                    ("= Puan A", "", out["score_a"]),
                    ("Kol (üst kol)", f"{inp.upper_arm_deg:.0f}°" + (" · sarkıyor/dayalı −1" if inp.arm_supported else ""),
                     out["upper_arm"]),
                    ("Dirsek (alt kol)", f"{inp.elbow_deg:.0f}°", out["lower_arm"]),
                    ("Bilek", yn[inp.wrist_over15], out["wrist"]),
                    ("→ Tablo B", "", out["table_b"]),
                    ("Tutuş", ["İyi", "Orta", "Kötü", "Kabul edilemez"][inp.coupling], out["coupling"]),
                    ("= Puan B", "", out["score_b"]),
                    ("Tablo C (A × B)", "", out["score_c"]),
                    ("Aktivite", "", out["activity"]),
                    ("= REBA", "", out["reba"])], columns=["Madde", "Ölçüm / yanıt", "Puan"])
                st.dataframe(items, hide_index=True, width="stretch")

                def hl(df, r_, c_):
                    return df.style.apply(lambda _: pd.DataFrame(
                        [["background-color:#ffd27a;font-weight:700" if (i_ == r_ and j_ == c_) else ""
                          for j_ in range(df.shape[1])] for i_ in range(df.shape[0])],
                        index=df.index, columns=df.columns), axis=None)
                ta = pd.DataFrame([[rb.TABLE_A[t][n][l] for n in range(3) for l in range(4)] for t in range(5)],
                                  index=[f"bel {t + 1}" for t in range(5)],
                                  columns=[f"boyun {n + 1}·bacak {l + 1}" for n in range(3) for l in range(4)])
                tb = pd.DataFrame([[rb.TABLE_B[u][la][w] for la in range(2) for w in range(3)] for u in range(6)],
                                  index=[f"kol {u + 1}" for u in range(6)],
                                  columns=[f"dirsek {la + 1}·bilek {w + 1}" for la in range(2) for w in range(3)])
                tcd = pd.DataFrame(rb.TABLE_C, index=[f"A {a_ + 1}" for a_ in range(12)],
                                   columns=[f"B {b_ + 1}" for b_ in range(12)])
                st.markdown("**Tablo A** (bel × boyun × bacaklar)")
                st.dataframe(hl(ta, min(out["trunk"], 5) - 1, (out["neck"] - 1) * 4 + min(out["legs"], 4) - 1))
                st.markdown("**Tablo B** (kol × dirsek × bilek)")
                st.dataframe(hl(tb, out["upper_arm"] - 1, (out["lower_arm"] - 1) * 3 + min(out["wrist"], 3) - 1))
                st.markdown("**Tablo C** (Puan A × Puan B)")
                st.dataframe(hl(tcd, out["score_a"] - 1, out["score_b"] - 1))
                if out["uses_unverified_cell"]:
                    st.info("Bu sonuçta kaynağı doğrulanmamış bir tablo hücresi kullanıldı (bkz. DECISIONS.md).")

        if st.button("Sonucu kaydet", help="Tüm aday anların puanlarını CSV/JSON olarak outputs/final/uygulama/ "
                                           "altına yazar; değerlendirme süresi bu sayfa açıldığından beri ölçülür."):
            rows, skipped = [], []
            for i in cands:
                u = answers(i)
                if u["knee_add_user"] is None:
                    skipped.append(i)
                    continue
                r_i = series.iloc[i]
                _, o = an.frame_reba(r_i, offset, u)
                rows.append({"kare": int(i), "t_sec": round(float(r_i["t_sec"]), 3),
                             "govde_kalibre_deg": round(float(trunk[i]), 2), "ust_kol_deg": round(float(r_i["upper_arm"]), 2),
                             "dirsek_deg": round(float(r_i["elbow"]), 2), "diz_deg": round(float(r_i["knee"]), 2),
                             "ayak_bilegi_guveni": round(float(r_i["ankle_vis"]), 3),
                             "kol_sarkiyor_onerisi": arm_hang(i)[0],
                             **{k: (";".join(v) if isinstance(v, list) else v) for k, v in o.items()},
                             **{f"girdi_{k}": v for k, v in u.items()}})
            if rows:
                df = pd.DataFrame(rows)
                worst = df.loc[df["reba"].idxmax()]
                elapsed = time.time() - ss.t_start
                base = export("reba", {"degerlendirme_suresi_s": round(elapsed, 1), "riskli_kare_sayisi": len(cands),
                                       "puanlanan_kare": len(rows), "en_yuksek_reba": int(worst["reba"]),
                                       "risk": worst["risk_level"]}, {"reba": df})
                st.success(f"Kaydedildi: {base.name}_reba.csv")
            if skipped:
                st.warning("Dizi ölçülemeyen ve yanıtlanmamış adaylar kaydedilmedi: "
                           + ", ".join(f"Aday {cands.index(i) + 1}" for i in skipped))
    next_button("sure", "İş süresi")

# ================================================================ 4 · İŞ SÜRESİ
elif ss.adim == "sure":
    lead_row("Program işin kaç kez tekrarlandığını buldu ve bir tekrarın standart süresini hesapladı.")
    cal_notice()
    auto = cached_cycles(str(video_path), mtime, round(offset, 3), *cparams)
    sig = (str(video_path), round(offset, 3), cparams)
    auto_view = pd.DataFrame({"başlangıç (s)": (auto["start_frame"] / fps).round(2),
                              "bitiş (s)": (auto["end_frame"] / fps).round(2)})
    if ss.get("cyc_sig") != sig:
        ss.cyc_sig, ss.cyc_current = sig, auto_view
        ss.pop("cyc_editor", None)
    if "cyc_editor" not in ss:
        ss.cyc_base = ss.cyc_current
    with st.expander("Tekrarları düzelt (isteğe bağlı)"):
        st.caption("Başlangıç/bitiş saniyesini değiştirebilir, satır ekleyip silebilirsiniz.")
        edited = st.data_editor(ss.cyc_base, num_rows="dynamic", hide_index=True, width="stretch", key="cyc_editor")
    ss.cyc_current = edited
    e = edited.dropna()
    e = e[e["bitiş (s)"] > e["başlangıç (s)"]].sort_values("başlangıç (s)").reset_index(drop=True)
    cyc = pd.DataFrame({"cycle": np.arange(1, len(e) + 1),
                        "start_frame": (e["başlangıç (s)"] * fps).round().astype(int),
                        "end_frame": (e["bitiş (s)"] * fps).round().astype(int)})
    changed = len(cyc) != len(auto) or bool((np.abs(cyc[["start_frame", "end_frame"]].to_numpy()
                                                    - auto[["start_frame", "end_frame"]].to_numpy()) > 1).any())
    if not len(cyc):
        st.warning("Bu videoda tekrar bulunamadı.")
        st.stop()
    cyc = add_cycle_end(cyc)
    n_full = int(cyc["tam"].sum())
    st.markdown(f'<div class="say" style="font-size:1.7rem">Videoda <b>{len(cyc)} tekrar</b> bulundu, '
                f'<b>{n_full} tam çevrim</b> ortalamaya alındı{" (elle düzeltildi)" if changed else ""}.</div>',
                unsafe_allow_html=True)
    span = max(1, n_frames - 1)
    st.markdown(strip_html(t_levels, boxes=[(r.start_frame / span, r.end_frame / span, r.cycle if r.tam else EKSIK)
                                            for r in cyc.itertuples()]), unsafe_allow_html=True)
    if not n_full:
        st.warning("Ortalama için en az bir tam çevrim gerekir: bir tekrarın ardından bir sonraki tekrar başlamış "
                   "olmalı. Videoda yeterli tekrar yok.")
        st.stop()
    st.write("")
    q = st.columns([1, 1, 2.2], gap="large")
    ss.setdefault("w_hiz", 100)
    ss.setdefault("w_pay", 15)
    rating = q[0].number_input("Çalışma hızı (normal = 100)", 50, 150, step=5, key="w_hiz",
                               help="Kişi normalden hızlı çalışıyorsa 100'ün üstü, yavaşsa altı (hız değerlendirmesi).")
    allowance = q[1].number_input("Mola/yorgunluk payı (%)", 0, 100, step=1, key="w_pay",
                                  help="Dinlenme, kişisel ihtiyaç ve yorgunluk için eklenen pay.") / 100
    c, s = standard_time(cyc, fps, rating, allowance)
    with q[2]:
        st.markdown(f'<div class="big" style="background:#e8f0fc;color:#0b3d91"><div class="l2">'
                    f'Bir tekrarın ölçülen süresi <b>{tr(s["gz_mean_s"])} s</b> → standart süre '
                    f'<b>{tr(s["sz_mean_s"])} s</b></div>'
                    f'<div style="font-size:1rem;margin-top:.3rem">Bunun içinde belin eğik geçen süresi '
                    f'<b>{tr(s["egik_mean_s"])} s</b></div></div>', unsafe_allow_html=True)
    st.caption("Ölçülen süre, bir tekrarın başlangıcından sonrakinin başlangıcına kadardır; tekrarlar arasındaki bekleme "
               "dahildir. Son tekrarın ardından başka bir tekrar başlamadığı için o tekrar \"eksik çevrim\" sayılır; "
               "ortalamaya ve standart süreye girmez. Standart süre = ölçülen süre × (çalışma hızı / 100) × (1 + pay) "
               "(Kanawaty, 1992). Eğik geçen süre ayrı bir değerdir ve standart süreye girmez.")
    with st.expander("Ayrıntılı grafik ve tablo"):
        st.pyplot(detail_plot(cycles=cyc), clear_figure=True)
        st.dataframe(c.assign(**{"başlangıç (s)": c["start_frame"] / fps, "bitiş (s)": c["end_frame"] / fps,
                                 "durum": np.where(c["tam"], "tam çevrim", EKSIK)})[
            ["cycle", "durum", "başlangıç (s)", "bitiş (s)", "gz_s", "egik_s", "nz_s", "sz_s"]].rename(columns={
                "cycle": "tekrar", "gz_s": "ölçülen (s)", "egik_s": "eğik geçen (s)", "nz_s": "hıza göre (s)",
                "sz_s": "standart (s)"}).round(2),
            hide_index=True, width="stretch")
    if st.button("Sonucu kaydet"):
        shares = band_time_share(trunk, fps)                      # bantlar videonun tamamını kapsar (çevrimle sınırlı değil)
        basis = f"Videonun tamamı, {shares.loc[shares['aci'] == 'Gövde', 'kare'].sum() / fps:.1f} s".replace(".", ",")
        shares = shares.rename(columns={"sure_s": f"sure_s ({basis})", "oran_yuzde": f"oran_yuzde ({basis})"})
        base = export("standart_zaman", {**s, "cevrimler_elle_duzeltildi": bool(changed), "bant_kapsami": basis},
                      {"cevrimler": c, "bantlar": shares})
        st.success(f"Kaydedildi: {base.name}_cevrimler.csv")

# ================================================================ ZOR KOŞULLAR
elif ss.adim == "zor":
    lead_row("Görüntü kötüleşince (sis, yağmur, karanlık…) program kişiyi hâlâ doğru görüyor mu? "
             "Kaydırıcılarla deneyin.", with_legend=False)
    if ss.get("w_t") is not None:
        idx = int(min(round(ss.w_t * fps), n_frames - 1))
    elif ss.get("qp_kare") is not None:
        idx = int(min(ss.qp_kare, n_frames - 1))
    else:
        idx = candidates(str(video_path), mtime, round(offset, 3), 3, 1.5)[0]
    cols = st.columns(len(HARD), gap="medium")
    params = {}
    for col, (k, (label, arg, vals)) in zip(cols, HARD.items()):
        ss.setdefault(f"w_z_{k}", "Yok")
        v = col.select_slider(label, AMOUNT, key=f"w_z_{k}")
        params[arg] = vals[AMOUNT.index(v)]
    rgb = an.read_frame(video_path, idx)[:, :, ::-1].copy()
    bad = an.degrade(rgb, **params)
    det = image_landmarker()
    p_clean, p_bad = an.detect_image(det, rgb), an.detect_image(det, bad)
    a_clean, v_clean = an.trunk_from_points(p_clean, meta["side"], meta["facing_sign"])
    a_bad, v_bad = an.trunk_from_points(p_bad, meta["side"], meta["facing_sign"])
    box = person_box(str(video_path), mtime)

    def view(img_rgb, pts, ang):
        out, p = _fit(img_rgb[:, :, ::-1].copy(), pts, box, 500)
        lev = trunk_level(ang - offset) if np.isfinite(ang) else None
        _paint(out, p, meta["side"], blur, lev, pts is not None)
        return out[:, :, ::-1]

    if p_bad is None or not np.isfinite(v_bad) or v_bad < VIS_THR:
        verdict, bg, fg = "Program kişiyi göremiyor", "#8b9198", "#ffffff"
    elif an.silent_error(a_clean, a_bad, v_bad):
        verdict, bg, fg = "Program yanılıyor ama emin görünüyor — sessiz hata", "#d43d3d", "#ffffff"
    elif np.isfinite(a_clean) and abs(a_bad - a_clean) <= an.SILENT_DEV_DEG:
        verdict, bg, fg = "Program hâlâ doğru görüyor", "#2e9d5b", "#ffffff"
    else:   # sapma büyük ama program da emin değil
        verdict, bg, fg = "Program kişiyi göremiyor", "#8b9198", "#ffffff"
    c1, c2, c3 = st.columns([1, 1, 1.3], gap="large")
    c1.markdown('<div class="sub">Temiz görüntü</div>', unsafe_allow_html=True)
    c1.image(view(rgb, p_clean, a_clean), width="content")
    c2.markdown('<div class="sub">Bozulmuş görüntü</div>', unsafe_allow_html=True)
    c2.image(view(bad, p_bad, a_bad), width="content")
    with c3:
        st.markdown(f'<div class="big" style="background:{bg};color:{fg};margin-top:2.2rem">'
                    f'<div class="l1" style="font-size:2rem">{verdict}</div></div>', unsafe_allow_html=True)
        if np.isfinite(a_clean) and np.isfinite(a_bad):
            st.markdown(f'<div class="say">Bel eğimi temizde <b>{round(a_clean - offset)}°</b>, bozulmuşta '
                        f'<b>{round(a_bad - offset)}°</b>.</div>', unsafe_allow_html=True)
        with st.expander("Nasıl karar veriliyor?"):
            st.caption("Program her noktaya bir eminlik değeri verir. Bozulmuş görüntüde program eminken bel açısı "
                       "temizden 10°'den fazla saparsa buna sessiz hata denir: program yanıldığını bilmez. "
                       "Eminlik çok düşükse ya da kişi bulunamazsa 'göremiyor' sayılır. "
                       f"Bu karede eminlik: {tr(v_bad, 2) if np.isfinite(v_bad) else '—'}.")
        st.caption("Kare, “Duruşa bak” adımında seçilen andır.")
