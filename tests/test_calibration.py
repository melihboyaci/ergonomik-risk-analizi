"""Uygulamanın varsayılan kalibrasyonu ("en sakin dik bölüm") testleri.

Hata: eski varsayılan (ilk 3 s) squat.mp4'te kişi çömelmeye başlarken ölçüyordu (ortalama +12°); dik duran
karelerde gövde −19° görünüyordu. Yeni varsayılan, açının en az değiştiği ve |açı|'nın küçük olduğu ≥1 s'lik
bölümü kullanır.

"Hareketsiz dik kare" kalibrasyondan bağımsız tanımlanır: önerilen çevrimlerin dışında kalan ve ±0,5 s
çevresinde gövde açısının standart sapması 1°'nin altında olan kareler.
"""
import sys
from pathlib import Path

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

REPORT_OFFSET = -6.12   # ön rapor: standing.mp4 ortalaması


def _series(name):
    import analysis as an
    from common import find_video
    v = find_video(name)
    if v is None:
        pytest.skip(f"{name} videosu yok")
    lm, meta, _ = an.load_or_extract(v)
    return an.compute_series(lm, meta), meta["fps"]


def _still_upright(series, fps):
    from standard_time import detect_cycles
    y = series["trunk"]
    sd = y.rolling(int(fps), center=True).std()
    still = (sd < 1.0).to_numpy().copy()
    cyc = detect_cycles(y.to_numpy(), fps)
    for r in cyc.itertuples():
        still[max(0, r.start_frame - int(fps // 2)):r.end_frame + int(fps // 2)] = False
    return still


@pytest.mark.parametrize("name", ["standing", "squat", "stoop"])
def test_auto_offset_near_report_value(name):
    import analysis as an
    s, fps = _series(name)
    off, sd, win, warn = an.calibration_auto(s, fps=fps)
    assert warn is None and win is not None
    assert win[1] - win[0] >= 0.95                       # ≥1 s'lik pencere (kare yuvarlaması payı)
    assert sd < 2.0
    # ön rapordaki değere (≈ −6°) yakın: aynı kişi, aynı kamera düzeni
    assert abs(off - REPORT_OFFSET) < 1.5, off


@pytest.mark.parametrize("name", ["standing", "squat"])
def test_still_upright_frames_are_upright(name):
    import analysis as an
    s, fps = _series(name)
    off, _, _, _ = an.calibration_auto(s, fps=fps)
    still = _still_upright(s, fps)
    assert still.sum() > fps                             # en az 1 s'lik hareketsiz dik bölüm var
    cal = np.abs((s["trunk"] - off).to_numpy()[still])
    assert np.median(cal) < 1.5
    # standing.mp4: tüm hareketsiz kareler |açı| < 5° (en büyük 1,9°).
    # squat.mp4: 410 karenin 8'i (5,78–5,90 s) 5,0–5,3°: kişi o an başı önde, omuzları hafif öne düşmüş
    # duruyor (kare 351'e bakıldı) — kalibrasyon hatası değil, gerçek duruş farkı. Bu yüzden %97 ve 6° sınırı.
    assert np.mean(cal < 5) >= 0.97, np.mean(cal < 5)
    assert cal.max() < 6, cal.max()


def test_first_seconds_would_have_failed_on_squat():
    """Hatanın kaydı: ilk 3 s ortalaması squat'ta dik duruş değildir (uyarı verir, |ofset| büyük)."""
    import analysis as an
    s, fps = _series("squat")
    off, _, warn = an.calibration_from_range(s, 0, 3)
    assert warn is not None and off > 5


def test_no_calm_upright_section_turns_calibration_off():
    import analysis as an
    import pandas as pd
    t = np.arange(600) / 60
    s = pd.DataFrame({"t_sec": t, "trunk": 40 + 30 * np.sin(2 * np.pi * t / 2)})   # sürekli eğilip kalkan
    off, sd, win, warn = an.calibration_auto(s, fps=60)
    assert off == 0.0 and win is None and warn
