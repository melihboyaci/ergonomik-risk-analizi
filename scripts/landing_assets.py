"""
landing_assets.py - Açılış sayfasının hazır görselleri ve sayıları (app/assets/). Hesaplama kodu olduğu gibi kullanılır.

Üretilenler:
  hero_stoop.jpg + hero_stoop.json : stoop.mp4'ün uygulamanın seçtiği EN RİSKLİ adayı (uygulamadaki "candidates" ile aynı
      sıralama), yüzü bulanık, iskelet çizili, gövde çizgisi bel puanının renginde. JSON'daki bel açısı ve REBA, uygulamanın
      aynı kare için hesapladığı değerlerdir (tests/test_landing_assets.py uygulamayla karşılaştırır).
      Senaryo (b), scripts/scenario_table.py ile aynı: yük 5–10 kg, tutuş orta, sık tekrar (>4/dk), boyun/bilek hayır;
      dizler düz (stoop'un gerçek duruşu); "kol sarkıyor (−1)" programın önerdiği gibi. Yük ve tekrar kullanıcı girdisidir.
  kanit.json : üç kanıt sayısı, outputs/ dosyalarından hesaplanır:
      - gövde açısında elle ölçümle ortalama mutlak fark (49 doğrulama karesi; reba_eval.load_frames)
      - squat ile stoop'un en büyük gövde eğimi farkı (outputs/*_angle_stats.json)
      - bozulma testindeki bozulma türü sayısı (outputs/degradation/degradation_table.csv)
  adim_2..4.jpg : "Nasıl çalışır" kesitleri, outputs/final/figures/ui/ ekran görüntülerinden kırpılır.

outputs/ ve videos/ depoda olmadığı için sayfa bu hazır dosyaları okur. Yeniden üretmek için:
    .venv\\Scripts\\python scripts\\landing_assets.py
"""
import json
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import analysis as an                                   # noqa: E402
import reba as rb                                       # noqa: E402
import reba_eval as ev                                  # noqa: E402
from common import VIS_THR, find_video                  # noqa: E402
from pose_extract import draw_skeleton, landmarks_array  # noqa: E402

ASSETS = ROOT / "app" / "assets"
UI = ROOT / "outputs" / "final" / "figures" / "ui"
OUT = ROOT / "outputs"
# app/app.py LEVELS ile aynı renkler (tests/test_landing_assets.py eşitliği denetler)
LEVEL_HEX = {1: "#2e9d5b", 2: "#f2c230", 3: "#ef7d1a", 4: "#d43d3d"}
LEVEL_NAME = {1: "Düşük", 2: "Orta", 3: "Yüksek", 4: "Çok yüksek"}
# Kesitler: adım -> [(ekran görüntüsü, (x0, y0, x1, y1)), ...] 1920x1080 kaynakta; birden fazla kesit alt alta
# birleştirilir. Hepsi 2:1 oranına çıkar. 4. adım: REBA sonuç kartı + standart süre bölümü.
CROPS = {   # video karesi içeren bölgeler özellikle dışarıda bırakılır (kişi görüntüsü açılış sayfasında yer almaz)
    2: [("2_durusa_bak.png", (655, 222, 1715, 590))],
    3: [("3_risk_puani.png", (830, 265, 1715, 480)), ("3_risk_puani.png", (830, 680, 1715, 815))],
    4: [("3_risk_puani.png", (835, 675, 1710, 815)), ("4_is_suresi.png", (205, 340, 1710, 615))],
}


def imread(path):
    """cv2.imread Windows'ta ASCII dışı yollarda (disiplinlerarası) okuyamaz; baytlardan çözülür."""
    return cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_COLOR)


def imwrite(path, img, quality=88):
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
    assert ok
    Path(path).write_bytes(buf.tobytes())


def reba_level(total):
    """app/app.py reba_level ile aynı: 1-3 düşük, 4-7 orta, 8-10 yüksek, 11-15 çok yüksek."""
    return 1 if total <= 3 else 2 if total <= 7 else 3 if total <= 10 else 4


def person_box(lm, meta, path):
    """app/app.py person_box ile aynı: tüm videodaki noktaların %1-99 dilimi + pay."""
    pts = landmarks_array(lm)
    ok = pts[:, :, 2] >= VIS_THR
    x, y = pts[:, :, 0][ok], pts[:, :, 1][ok]
    W, H = int(meta.get("width") or 0), int(meta.get("height") or 0)
    if not W or not H:
        H, W = an.read_frame(path, 0).shape[:2]
    x0, x1 = np.percentile(x, [1, 99])
    y0, y1 = np.percentile(y, [1, 99])
    m = 0.08 * (y1 - y0)
    x0, x1, y0, y1 = x0 - 2 * m, x1 + 2 * m, y0 - 1.5 * m, y1 + m
    w_need = 0.62 * (y1 - y0)
    if x1 - x0 < w_need:
        c = (x0 + x1) / 2
        x0, x1 = c - w_need / 2, c + w_need / 2
    return int(max(0, x0)), int(max(0, y0)), int(min(W, x1)), int(min(H, y1))


def frame_box(lm, idx, shape, aspect=0.8):
    """Hero için bu karedeki noktalara göre sıkı kutu (genişlik/yükseklik = aspect), boşluk payıyla. Güveni düşük
    noktalar da (ayak bileği gibi) kutuya katılır ki baş ve ayaklar kesilmesin."""
    H, W = shape[:2]
    p = landmarks_array(lm)[idx]
    ok = (p[:, 0] > 0) & (p[:, 0] < W) & (p[:, 1] > 0) & (p[:, 1] < H)
    x0, x1 = p[ok, 0].min(), p[ok, 0].max()
    y0, y1 = p[ok, 1].min(), p[ok, 1].max()
    h = (y1 - y0) * 1.6
    w = max((x1 - x0) * 1.55, h * aspect)
    h = max(h, w / aspect)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2 + 0.06 * h
    bx0, by0 = int(max(0, cx - w / 2)), int(max(0, cy - h / 2))
    return bx0, by0, int(min(W, bx0 + w)), int(min(H, by0 + h))


def blur_head(img, p, thr=0.3):
    """Hero için ek önlem: baş öne eğikken yüz noktalarının kutusu gözlüğü/kulağı açıkta bırakabilir. Yüz noktalarının
    çevresindeki daha geniş bir daire, kenarı yumuşatılarak ağır biçimde bulanıklaştırılır."""
    ok = p[an.FACE_IDX, 2] >= thr
    if not ok.any():
        return img
    xy = p[an.FACE_IDX][ok, :2]
    cx, cy = xy.mean(axis=0)
    r = max(np.ptp(xy[:, 0]), np.ptp(xy[:, 1]), 0.05 * max(img.shape[:2])) * 1.1 * 1.9
    k = int(r) | 1
    blurred = cv2.GaussianBlur(img, (k, k), 0)
    mask = np.zeros(img.shape[:2], np.float32)
    cv2.circle(mask, (int(cx), int(cy)), int(r), 1.0, -1, cv2.LINE_AA)
    mask = cv2.GaussianBlur(mask, (0, 0), r * 0.18)[:, :, None]
    img[:] = (img * (1 - mask) + blurred * mask).astype(np.uint8)
    return img


def hero():
    path = find_video("stoop")
    lm, meta, _ = an.load_or_extract(path)
    s = an.compute_series(lm, meta)
    off = an.calibration_auto(s, fps=meta["fps"])[0]
    # uygulamadaki candidates(): 3 aday, varsayılan girdilerle REBA'ya (eşitlikte ham bele) göre en riskliden başlayarak
    picks = an.risky_frames(s, round(off, 3), n=3, min_sep_s=1.5)
    score_of = {i: an.frame_reba(s.iloc[i], round(off, 3), {"knee_add_user": 0})[1]["reba"] for i in picks}
    idx = int(sorted(picks, key=lambda i: (score_of[i], s["trunk"].iloc[i]), reverse=True)[0])
    row = s.iloc[idx]
    trunk = float(row["trunk"] - off)
    hang, _ = an.arm_hanging(lm, meta, idx, trunk)
    # Senaryo (b) (scripts/scenario_table.py ile aynı): yük 5–10 kg (uygulamada 5 kg), tutuş orta, sık tekrar (aktivite +1),
    # kol sarkıyor önerisi programdan, dizler düz (stoop'un gerçek duruşu). Yük ve tekrar KULLANICI GİRDİSİDİR.
    user = {"knee_add_user": 0, "arm_supported": bool(hang), "load_kg": 5.0, "coupling": 1, "activity": 1}
    _, out = an.frame_reba(row, off, user)
    t_level = min(4, rb.trunk_score(trunk))

    info = {"video": "stoop.mp4", "kare": idx, "t_sn": round(float(row["t_sec"]), 2),
            "bel_deg": int(round(trunk)), "bel_puan": int(t_level),
            "reba": int(out["reba"]), "reba_seviye": reba_level(out["reba"]), "risk": out["risk_level"],
            "senaryo": "b", "varsayimlar": {"yuk": "5–10 kg", "tutus": "orta", "tekrar": "sık", "dizler": "düz",
                                           "kol_sarkiyor_onerisi": bool(hang)},
            "kalibrasyon_ofset_deg": round(float(off), 2)}
    (ASSETS / "hero_stoop.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    return info


def evidence_values():
    """Üç kanıt sayısı, outputs/ dosyalarından (dosya yazmaz)."""
    d = ev.load_frames()
    mae = float((d["trunk_sys_deg"] - d["trunk_manual_deg"]).abs().mean())
    mx = {v: json.loads((OUT / f"{v}_angle_stats.json").read_text(encoding="utf-8"))["trunk"]["max_smooth_deg"]
          for v in ("squat", "stoop")}
    t = pd.read_csv(OUT / "degradation" / "degradation_table.csv", encoding="utf-8-sig")
    kinds = sorted(set(t["type"]) - {"Temiz"})
    return {"ortalama_fark_deg": round(mae, 1), "dogrulama_kare": int(len(d)),
            "ayrisma_deg": round(mx["stoop"] - mx["squat"], 1), "kosul_sayisi": len(kinds), "kosullar": kinds}


def evidence():
    info = evidence_values()
    (ASSETS / "kanit.json").write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    return info


def crops():
    for k, parts in CROPS.items():
        tiles = []
        for name, (x0, y0, x1, y1) in parts:
            img = imread(UI / name)
            if img is None:
                raise FileNotFoundError(UI / name)
            tile = img[y0:y1, x0:x1]
            tiles.append(cv2.resize(tile, (800, int(tile.shape[0] * 800 / tile.shape[1])), interpolation=cv2.INTER_AREA))
            tiles.append(np.full((10, 800, 3), 255, np.uint8))
        piece = np.vstack(tiles[:-1])
        out = np.full((400, 800, 3), 255, np.uint8)
        top = max(0, (400 - piece.shape[0]) // 2)
        out[top:top + min(400, piece.shape[0])] = piece[:400]
        imwrite(ASSETS / f"adim_{k}.jpg", out)


def main():
    print(hero())
    print(evidence())
    crops()
    print("kesitler:", [f"adim_{k}.jpg" for k in CROPS])


if __name__ == "__main__":
    main()
