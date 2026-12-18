"""
standard_time.py - Gövde açısı eğrisinden çevrim önerisi, standart zaman hesabı ve açı bantlarında geçen süre.

Çevrim tespiti (kalibre, yumuşatılmış gövde açısı y üzerinde):
  1. Tepe noktaları: scipy.signal.find_peaks, en az `prominence` derece belirginlik, tepeler arası en az
     `min_cycle_s` saniye, tepe yüksekliği en az `min_peak_deg`.
  2. Eşik: thr = taban + frac * (tepe - taban); taban = y'nin 10. yüzdeliği.
  3. Her tepe için çevrim başlangıcı = tepeden geriye giderken y'nin ilk kez thr altına indiği karenin bir sonrası,
     bitişi = tepeden ileri giderken y'nin ilk kez thr altına indiği kare. Video sınırına dayanan çevrim
     "kismi" olarak işaretlenir.
  [start_frame, end_frame] gövdenin eşiğin üstünde olduğu (eğik geçen) bölümdür; kullanıcı arayüzde sınırları
  düzeltebilir.

Çevrim süresi (18.12.2026 düzeltmesi): bir tekrarın BAŞLANGICINDAN bir sonrakinin BAŞLANGICINA kadar; son tekrar için
  kendi başlangıcından bitişine kadar (`cycle_end_frame`). Tekrarlar arasındaki dik bekleme çevrime dahildir. Eğik geçen
  süre ayrı bir değerdir (`egik_s`); eskiden çevrim süresi olarak bu kullanılıyordu (DECISIONS.md).

Eksik çevrim (18.12.2026 kararı): son tekrarın ardından başka bir başlangıç olmadığı için o tekrar tam çevrim değildir
  (`tam = False`). Süreleri (gz/nz/sz) NaN yapılır; ortalamaya, standart sapmaya ve standart zamana GİRMEZ. Ortalamalar
  yalnızca tam çevrimlerden alınır; N tekrar bulunur, M = N − 1 tam çevrim ortalamaya girer.

Standart zaman (Kanawaty, 1992):  GZ = çevrim süresi,  NZ = GZ x R/100,  SZ = NZ x (1 + a)
  R: hız değerlendirmesi (normal = 100), a: pay oranı (ör. %15 -> 0,15). İkisi de kullanıcı girdisidir.
"""
from dataclasses import dataclass

import numpy as np
import pandas as pd
from scipy.signal import find_peaks

from reba import trunk_score, upper_arm_score


@dataclass
class CycleParams:
    prominence: float = 15.0     # derece
    min_cycle_s: float = 1.0     # tepeler arası en kısa süre (s)
    min_peak_deg: float = 20.0   # tepe en az bu kadar eğik olmalı (REBA'nın ilk sınırı)
    frac: float = 0.25           # başlangıç/bitiş eşiği: taban + frac * (tepe - taban)


def add_cycle_end(cycles):
    """`cycle_end_frame` ve `tam` sütunlarını ekler. cycle_end_frame: tekrarın başlangıcından bir sonrakinin başlangıcı;
    sonuncuda kendi bitişi. tam: son tekrar False (eksik çevrim), diğerleri True."""
    c = cycles.copy().reset_index(drop=True)
    nxt = c["start_frame"].shift(-1)
    c["cycle_end_frame"] = nxt.where(nxt.notna(), c["end_frame"]).astype(int)
    c["tam"] = nxt.notna()
    return c


def detect_cycles(trunk_cal, fps, params=CycleParams()):
    """Döner: DataFrame(cycle, start_frame, end_frame, peak_frame, peak_deg, partial, cycle_end_frame)."""
    y = np.asarray(trunk_cal, dtype=float)
    y = pd.Series(y).interpolate(limit_direction="both").to_numpy()
    peaks, _ = find_peaks(y, prominence=params.prominence, distance=max(1, int(params.min_cycle_s * fps)),
                          height=params.min_peak_deg)
    base = float(np.percentile(y, 10))
    rows, prev_end = [], 0
    for i, p in enumerate(peaks):
        thr = base + params.frac * (y[p] - base)
        nxt = peaks[i + 1] if i + 1 < len(peaks) else len(y) - 1
        below_before = np.where(y[prev_end:p] < thr)[0]
        start = prev_end + below_before[-1] + 1 if len(below_before) else prev_end
        below_after = np.where(y[p:nxt + 1] < thr)[0]
        end = p + below_after[0] if len(below_after) else nxt
        partial = (len(below_before) == 0 and start == 0) or (len(below_after) == 0 and end == len(y) - 1)
        rows.append({"cycle": i + 1, "start_frame": int(start), "end_frame": int(end), "peak_frame": int(p),
                     "peak_deg": float(y[p]), "partial": bool(partial)})
        prev_end = end
    return add_cycle_end(pd.DataFrame(rows, columns=["cycle", "start_frame", "end_frame", "peak_frame", "peak_deg",
                                                     "partial"]))


def standard_time(cycles, fps, rating=100.0, allowance=0.0):
    """Çevrim başına GZ/NZ/SZ, eğik geçen süre ve ortalamalar. cycles: start_frame, end_frame sütunları olan tablo
    (cycle_end_frame ve tam yoksa add_cycle_end ile türetilir). gz_s = çevrim süresi (başlangıçtan sonraki başlangıca),
    egik_s = start_frame–end_frame arası. Eksik (son) tekrarda gz/nz/sz NaN'dır ve ortalamalara girmez; egik_s yine
    ölçülür ama ortalaması yalnızca tam çevrimlerden alınır. rating: R (%), allowance: a (oran, 0.15 = %15)."""
    if rating <= 0 or allowance < 0:
        raise ValueError("R > 0 ve a >= 0 olmalı")
    c = add_cycle_end(cycles)
    c["gz_s"] = (c["cycle_end_frame"] - c["start_frame"]) / fps
    c["egik_s"] = (c["end_frame"] - c["start_frame"]) / fps
    c.loc[~c["tam"], "gz_s"] = np.nan
    c["nz_s"] = c["gz_s"] * rating / 100.0
    c["sz_s"] = c["nz_s"] * (1 + allowance)
    full = c[c["tam"]]
    nan = float("nan")
    summary = {"n_cycles": int(len(c)), "n_full": int(len(full)), "R": rating, "a": allowance,
               "gz_mean_s": float(full["gz_s"].mean()) if len(full) else nan,
               "nz_mean_s": float(full["nz_s"].mean()) if len(full) else nan,
               "sz_mean_s": float(full["sz_s"].mean()) if len(full) else nan,
               "gz_sd_s": float(full["gz_s"].std(ddof=1)) if len(full) > 1 else nan,
               "egik_mean_s": float(full["egik_s"].mean()) if len(full) else nan}
    return c, summary


TRUNK_BANDS = {1: "Dik (±5°)", 2: "5–20° öne / geriye", 3: "20–60° öne veya >20° geriye", 4: ">60° öne"}
UPPER_ARM_BANDS = {1: "−20° ile 20°", 2: "20–45° veya >20° geriye", 3: "45–90°", 4: ">90°"}


def band_time_share(trunk_cal, fps, upper_arm=None, frames=None):
    """Her REBA gövde (ve verilirse üst kol) bandında geçen süre ve oran. frames: yalnızca bu kareler (ör. çevrim içi)."""
    rows = []
    series = [("Gövde", trunk_cal, trunk_score, TRUNK_BANDS)]
    if upper_arm is not None:
        series.append(("Üst kol", upper_arm, upper_arm_score, UPPER_ARM_BANDS))
    for name, vals, fn, bands in series:
        v = np.asarray(vals, dtype=float)
        if frames is not None:
            v = v[np.asarray(frames, dtype=int)]
        v = v[np.isfinite(v)]
        scores = np.array([fn(a) for a in v], dtype=int)
        for s, label in bands.items():
            n = int((scores == s).sum())
            rows.append({"aci": name, "puan": s, "bant": label, "kare": n, "sure_s": n / fps,
                         "oran_yuzde": 100.0 * n / len(v) if len(v) else float("nan")})
    return pd.DataFrame(rows)
