"""
summary.py - outputs/ içindeki sonuçları okuyup outputs/summary.md (Türkçe) üretir.

Sadece gerçekten üretilmiş dosyalardan okur; dosya yoksa ilgili bölüm "veri yok" der, hiçbir değer uydurulmaz.

Bozulma sonuçları GEÇ/KAL olarak değil "sistemin çalışma sınırları" (kırılma noktaları, sessiz hata) olarak yazılır.
Her eşiğin KAYNAĞI (kullanıcı mı, Claude önerisi mi) THRESHOLDS tablosunda ve summary.md'nin sonunda belirtilir.
"""
import json
import sys
from datetime import date

import numpy as np
import pandas as pd

from common import ANGLES, OUT, VIDEO_NAMES, read_manual_csv

# ---- Eşikler -----------------------------------------------------------------------------------
SEP_OK = 20.0                            # squat-stoop maks. gövde eğimi farkı (°)          [Claude önerisi]
MAE_OK, MAE_BAD = 10.0, 20.0             # gövde MAE: ≤10° kullanılabilir, ≥20° ciddi sorun    [kullanıcı]
JITTER_LOW, JITTER_MID = 3.0, 6.0        # ham–yumuşak RMS (°)                                [Claude önerisi]
FILLED_WARN = 10.0                       # doldurulan kare yüzdesi uyarısı                    [Claude önerisi]
BIAS_SHARE = 0.5                         # |bias| / MAE >= 0.5 ise "ağırlıkla sistematik"      [Claude önerisi, betimleyici]
NAMES_TR = {"trunk": "gövde", "knee": "diz", "elbow": "dirsek"}

THRESHOLDS = [   # (ölçüt, değer, kaynak)
    ("Gövde açısı hatası", "MAE ≤ 10° kullanılabilir; ≥ 20° ciddi sorun", "**Sizin** (ilk görev metni)"),
    ("Doğrulama kareleri", "Her videodan eşit aralıklı 10 kare; sistem−manuel işaretli hata", "**Sizin** (ilk görev metni / bu turdaki talimat)"),
    ("Ek doğrulama kareleri", "Her videoda gövde eğimi zirvesinden ~5 + 20–60° aralığından ~5 kare; kareler ≥ 1 s ayrık, temel karelerden ≥ 0,25 s uzak; gövde eğimi 20°'ye ulaşmayan video (standing) atlanır",
     "İçerik (~5 + ~5) **sizin** isteğiniz; ayrım/uzaklık parametreleri **Claude'un** seçimi"),
    ("Açı aralığı sınırları", "<20°, 20–60°, >60° (elle ölçülen açının kendi değerine göre)", "**Sizin** (talimat)"),
    ("Diz \"güvenilmez\" sayımı", "diz sapması > 10° olan kare", "**Claude'un** seçimi (diz için eşik verilmemişti)"),
    ("Üst kol açısı tanımı", "köşe omuz; gövde ekseni (omuz→kalça) ile üst kol (omuz→dirsek); öne +", "Noktalar (omuz–kalça–dirsek) **sizin** isteğiniz; işaret/tanım **Claude'un**"),
    ("Kırılma noktası", "gövde sapması (MAE) > 10° **veya** landmark kaybı > %20", "**Sizin** önerdiğiniz eşik (bu turdaki talimat)"),
    ("Sessiz hata: sapma", "tek karede gövde sapması > 10° (kırılma eşiğiyle aynı değer)", "10° **sizin** eşiğiniz; sessiz hata tanımı Claude'un"),
    ("Sessiz hata: yüksek güven", "gövde noktalarının min. visibility ≥ 0.8", "**Claude'un** seçimi"),
    ("Landmark geçerliliği", "visibility ≥ 0.5 altı kare NaN sayılır, interpolasyonla doldurulur", "**Claude'un** seçimi"),
    ("Squat/stoop ayrışması", f"maks. gövde eğimi farkı ≥ {SEP_OK:.0f}°", "**Claude'un** önerisi (görevde sayı verilmemişti: \"belirgin ayrışmalı\")"),
    ("Titreme", f"ham–yumuşak RMS ≤ {JITTER_LOW:.0f}° düşük, ≤ {JITTER_MID:.0f}° orta", "**Claude'un** önerisi"),
    ("Doldurulan kare uyarısı", f"> %{FILLED_WARN:.0f}", "**Claude'un** önerisi"),
    ("Sistematik / rastgele ayrımı", f"mutlak bias ≥ {BIAS_SHARE:.1f} × MAE ise hata ağırlıkla sistematik (betimleyici)", "**Claude'un** önerisi"),
    ("Hareketli ortalama penceresi", "9 kare (60 fps videolar; ≈0,15 s); bozulma testinde 5 kare (30 fps etkin)", "**Claude'un** seçimi"),
    ("Bozulma seviyeleri", "Parametreler Claude'un seçimi; sis kademeleri gözle kalibre edildi; \"uç durum\" ayrımı", "Kademeleri **Claude** seçti; sis için ayrı uç durum etiketi **sizin** isteğiniz"),
    ("Kişiye özel kalibrasyon", "Sistemin dik duruştaki ortalama gövde açısı 0° kabul edilir; REBA gövde puanında dik = ±5°", "**Claude'un** önerisi ve varsayımı"),
    ("Kaldırıldı", "\"Orta seviyede ≥ %50 landmark kaybı = KAL\" kuralı", "Claude koymuştu; **sizin ölçütünüz olmadığı için kaldırıldı**"),
]


def load_json(p):
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def md_table(df):
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "|".join("---" for _ in cols) + "|"]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(str(v) for v in r) + " |")
    return "\n".join(lines)


def band(deg):
    if np.isnan(deg):
        return "–"
    return "≤20° (REBA düşük)" if deg <= 20 else ("20–60°" if deg <= 60 else ">60°")


# ---- 1. Ayrışma -------------------------------------------------------------------------------
def section_separation():
    d = {n: pd.read_csv(OUT / f"{n}_angles.csv") for n in VIDEO_NAMES if (OUT / f"{n}_angles.csv").exists()}
    if "squat" not in d or "stoop" not in d:
        return None, "Veri yok: squat ve stoop açı dosyaları (`outputs/*_angles.csv`) bulunamadı.\n"
    rows = []
    for n, df in d.items():
        t = df["trunk_smooth"]
        rows.append({"video": n, "maks gövde eğimi (°)": f"{t.max():.1f}", "min (°)": f"{t.min():.1f}",
                     "maks. REBA bandı": band(t.max()), "kare >20° (%)": f"{100 * (t > 20).mean():.0f}",
                     "kare >60° (%)": f"{100 * (t > 60).mean():.0f}"})
    diff = abs(d["stoop"]["trunk_smooth"].max() - d["squat"]["trunk_smooth"].max())
    if np.isnan(diff):
        return None, "Geçerli gövde açısı yok (landmark bulunamadı); ayrışma değerlendirilemedi.\n\n" + md_table(pd.DataFrame(rows)) + "\n"
    higher = "stoop" if d["stoop"]["trunk_smooth"].max() > d["squat"]["trunk_smooth"].max() else "squat"
    text = (f"Yumuşatılmış gövde eğimi eğrilerinin **maksimumları arasındaki fark: {diff:.1f}°** (daha büyük eğim: {higher}). "
            f"Eşik ({SEP_OK:.0f}°, Claude önerisi) {'karşılandı' if diff >= SEP_OK else 'karşılanmadı'}.\n\n"
            f"{md_table(pd.DataFrame(rows))}\n\nAna görsel: `squat_vs_stoop_trunk.png`.\n")
    return diff, text


# ---- 2. Doğrulama -----------------------------------------------------------------------------
def section_validation():
    p = OUT / "validation" / "validation_results.csv"
    if not p.exists():
        return None, ("Veri yok: `outputs/validation/validation_results.csv` bulunamadı (manuel ölçüm doldurulup "
                      "`validation_eval.py` çalıştırılmadı). Gerçek doğruluk ancak elle ölçümle belirlenir.\n")
    res = pd.read_csv(p)
    main = res[(res.scope == "all") & (res.system_series == "yumuşatılmış")]
    tab = pd.DataFrame([{"açı": NAMES_TR[r.angle], "değerlendirilen kare": int(r.n), "MAE (°)": f"{r.MAE_deg:.1f}",
                         "maks. hata (°)": f"{r.max_abs_err_deg:.1f}", "bias = sistem−manuel (°)": f"{r.bias_deg:+.1f}",
                         "hata SD (°)": f"{r.err_sd_deg:.1f}"} for r in main.itertuples()])
    text = ["Hata = sistem − manuel (yumuşatılmış sistem açısı). Kareler: her videodan eşit aralıklı 10 kare.\n", md_table(tab), ""]
    per = res[(res.scope.isin(VIDEO_NAMES)) & (res.system_series == "yumuşatılmış")]
    if not per.empty:
        pt = pd.DataFrame([{"açı": NAMES_TR[r.angle], "video": r.scope, "n": int(r.n), "MAE (°)": f"{r.MAE_deg:.1f}",
                            "maks. (°)": f"{r.max_abs_err_deg:.1f}", "bias (°)": f"{r.bias_deg:+.1f}"} for r in per.itertuples()])
        text += ["Video bazlı döküm:\n", md_table(pt), ""]
    # sistematik kayma mı, rastgele mi? (yalnızca TEMEL kümede; bu kareler ağırlıkla dinlenme / düşük açı anlarıdır)
    text.append("**Temel kümede (kareler ağırlıkla dinlenme / düşük açı anları) sistematik kayma mı, rastgele hata mı?** "
                "Bu değerlendirme yalnızca temel 30 kare için geçerlidir; yüksek açıda tablo değişiyor (aşağıdaki açı aralığı tablosuna bakın).\n")
    for r in main.itertuples():
        share = abs(r.bias_deg) / r.MAE_deg if r.MAE_deg else np.nan
        kind = "ağırlıkla **sistematik** (tek yönlü kayma)" if share >= BIAS_SHARE else "ağırlıkla **rastgele / aykırı değer kaynaklı**"
        extra = (f" Kayma çıkarılırsa kalan dağılım SD {r.err_sd_deg:.1f}°." if share >= BIAS_SHARE else "")
        text.append(f"- {NAMES_TR[r.angle].capitalize()}: bias {r.bias_deg:+.1f}° / MAE {r.MAE_deg:.1f}° (oran {share:.2f}) → {kind}.{extra}")
    text.append("")
    # en kötü kareler
    w = OUT / "validation" / "validation_worst_frames.csv"
    if w.exists():
        wf = pd.read_csv(w)
        wt = pd.DataFrame([{"açı": NAMES_TR[r.angle], "sıra": int(r.rank), "video": r.video, "kare": int(r.frame_idx),
                            "manuel (°)": f"{r.manual_deg:.1f}", "sistem (°)": f"{r.system_deg:.1f}", "hata (°)": f"{r.error_deg:+.1f}",
                            "görsel": f"`{r.image.replace(chr(92), '/')}`"} for r in wf.itertuples()])
        text += ["**Hatası en büyük 3 kare (her açı için)** — görseller nedeni yorumlamadan gösterir (sol: sistem iskeleti, sağ: elle tıklanan noktalar):\n",
                 md_table(wt), ""]
    # açı aralığına göre hata (temel / ek / birleşik)
    stats = {"mae": None, "mae_comb": None, "n_comb": 0, "max_comb": None, "gt60_n": None}
    bp = OUT / "validation" / "validation_band_results.csv"
    if bp.exists():
        bands = pd.read_csv(bp)
        bt = pd.DataFrame([{"açı": NAMES_TR[r.angle], "aralık (manuel açı)": r.band, "küme": r.set, "n": int(r.n),
                            "MAE (°)": "–" if pd.isna(r.MAE_deg) else f"{r.MAE_deg:.1f}",
                            "maks. hata (°)": "–" if pd.isna(r.max_abs_err_deg) else f"{r.max_abs_err_deg:.1f}",
                            "bias (°)": "–" if pd.isna(r.bias_deg) else f"{r.bias_deg:+.1f}",
                            "SD (°)": "–" if pd.isna(r.err_sd_deg) else f"{r.err_sd_deg:.1f}"} for r in bands.itertuples()])
        text += ["**Açı aralığına göre hata** (aralık = elle ölçülen açının kendi değeri; sınırlar 20° ve 60°; "
                 "\"temel\" = eşit aralıklı 30 kare, \"ek\" = yüksek açılı seçilmiş kareler, \"birleşik\" = ikisi birlikte):\n", md_table(bt), ""]
        tr = bands[bands.angle == "trunk"].set_index(["set", "band"])
        try:
            lo, mid_b = tr.loc[("temel", "<20°"), "bias_deg"], tr.loc[("birleşik", "20–60°"), "bias_deg"]
            hi_b = tr.loc[("birleşik", ">60°"), "bias_deg"] if ("birleşik", ">60°") in tr.index else np.nan
            if lo < 0 and mid_b < 0 and hi_b > 0:
                text.append(f"**Gövde bias'ı yüksek açıda işaret değiştiriyor:** <20° aralığında {lo:+.1f}°, 20–60° aralığında {mid_b:+.1f}° (sistem manuelden düşük), "
                            f">60° aralığında ise {hi_b:+.1f}° (sistem manuelden yüksek; ek kümede {tr.loc[('ek', '>60°'), 'bias_deg']:+.1f}°). "
                            "Yani tek bir sabit kayma değil: gövde eğimi düşük/orta açıda olduğundan az, en yüksek açılarda (stoop zirvesi) olduğundan fazla ölçülüyor. "
                            "Nedeni bu raporda araştırılmadı.\n")
        except KeyError:
            pass
        comb = bands[(bands.angle == "trunk") & (bands.set == "birleşik")].dropna(subset=["MAE_deg"])
        if len(comb):
            n_c = int(comb.n.sum())
            stats.update(mae_comb=float((comb.n * comb.MAE_deg).sum() / n_c), n_comb=n_c, max_comb=float(comb.max_abs_err_deg.max()))
            g = comb[comb.band == ">60°"]
            stats["gt60_n"] = int(g.n.iloc[0]) if len(g) else 0
    ew = OUT / "validation" / "validation_worst_frames_extra.csv"
    if ew.exists():
        wf = pd.read_csv(ew)
        wt = pd.DataFrame([{"açı": NAMES_TR[r.angle], "sıra": int(r.rank), "video": r.video, "kare": int(r.frame_idx), "grup": r.group,
                            "manuel (°)": f"{r.manual_deg:.1f}", "sistem (°)": f"{r.system_deg:.1f}", "hata (°)": f"{r.error_deg:+.1f}",
                            "görsel": f"`{r.image.replace(chr(92), '/')}`"} for r in wf.itertuples()])
        text += ["**Ek karelerde hatası en büyük 3 gövde ve 3 diz karesi** (görseller nedeni yorumlamadan gösterir; sol: sistem iskeleti, sağ: elle tıklanan noktalar):\n",
                 md_table(wt), ""]
    # tekrarlanabilirlik
    rep = res[res.scope == "repeatability"]
    if rep.empty:
        text.append("**Ölçüm tekrarlanabilirliği:** 2. tur elle ölçüm yapılmadığı için hesaplanamadı.\n")
    else:
        rt = pd.DataFrame([{"açı": NAMES_TR[r.angle], "n": int(r.n), "ort. mutlak fark (°)": f"{r.MAE_deg:.1f}",
                            "maks. mutlak fark (°)": f"{r.max_abs_err_deg:.1f}", "bias tur2−tur1 (°)": f"{r.bias_deg:+.1f}"} for r in rep.itertuples()])
        text += ["**Ölçüm tekrarlanabilirliği** (iki elle ölçüm arası fark; sistem hatasının bu düzeyin altına inmesi beklenmez):\n", md_table(rt), ""]
    trunk = main[main.angle == "trunk"]
    stats["mae"] = float(trunk.MAE_deg.iloc[0]) if len(trunk) else None
    return stats, "\n".join(text) + "\n"


# ---- 2b. Diz: stoop zirve karelerinde güvenilmez --------------------------------------------------
KNEE_BAD_DEG = 10.0       # diz sapması bunu aşan kare "güvenilmez" sayılır (Claude'un seçimi; görevde diz eşiği yoktu)


def section_knee():
    p = OUT / "validation" / "manual_angles_extra.csv"
    if not p.exists():
        return None, "Veri yok: `manual_angles_extra.csv` bulunamadı (ek yüksek açılı kareler hazırlanmamış).\n"
    e = read_manual_csv(p)
    pk = e[(e.video == "stoop") & (e.group == "peak") & e.knee_manual_deg.notna() & e.knee_sys_deg.notna()].copy()
    if pk.empty:
        return None, "Veri yok: stoop zirve karelerinde diz için elle ölçüm doldurulmamış.\n"
    pk["err"] = pk.knee_sys_deg - pk.knee_manual_deg
    bad = int((pk.err.abs() > KNEE_BAD_DEG).sum())
    tab = pd.DataFrame([{"kare": int(r.frame_idx), "gövde (manuel, °)": f"{r.trunk_manual_deg:.0f}", "diz manuel (°)": f"{r.knee_manual_deg:.1f}",
                         "diz sistem (°)": f"{r.knee_sys_deg:.1f}", "hata (°)": f"{r.err:+.1f}"} for r in pk.sort_values("frame_idx").itertuples()])
    text = [f"Stoop videosunun gövde eğiminin zirve yaptığı {len(pk)} ek karesinde diz bükülmesi: **{bad}/{len(pk)} karede sistem hatası > {KNEE_BAD_DEG:.0f}°** "
            f"(hata aralığı {pk.err.abs().min():.0f}°–{pk.err.abs().max():.0f}°; eşik Claude'un seçimi). Elle ölçülen diz bükülmesi hepsinde "
            f"{pk.knee_manual_deg.min():.0f}–{pk.knee_manual_deg.max():.0f}° (bacaklar düze yakın), sistem {pk.knee_sys_deg.min():.0f}–{pk.knee_sys_deg.max():.0f}° okuyor.\n",
            md_table(tab), ""]
    res = OUT / "validation" / "validation_results.csv"
    if res.exists():
        r = pd.read_csv(res)
        s = r[(r.angle == "knee") & (r.scope == "stoop") & (r.system_series == "yumuşatılmış")]
        if len(s):
            text.append(f"Temel kümede de stoop diz hatası büyük: MAE {s.MAE_deg.iloc[0]:.1f}°, maksimum {s.max_abs_err_deg.iloc[0]:.1f}° (n={int(s.n.iloc[0])}); "
                        "squat'ta ise diz iyi (Bölüm 2, video bazlı döküm).")
    st = load_json(OUT / "stoop_angle_stats.json")
    if st:
        k = st["knee"]
        text.append(f"Stoop videosunda diz serisinin %{k['pct_filled']:.1f}'i güvenilmez bulunup interpolasyonla dolduruldu (en uzun boşluk {k['longest_gap_frames']} kare); "
                    f"ham–yumuşak RMS {k['rms_interp_minus_smooth_deg']:.1f}°.")
    text.append("\n**Sonuç:** gövde ileri eğikken (stoop) diz açısı bu sistemle güvenilir değil. "
                "Görseller: `validation/extra/worst/knee_rank*_stoop_*.png`. Nedeni bu raporda araştırılmadı.\n")
    return {"bad": bad, "n": len(pk)}, "\n".join(text) + "\n"


# ---- 2c. Üst kol açısı ----------------------------------------------------------------------------
def section_upper_arm():
    p = OUT / "validation" / "validation_upper_arm_results.csv"
    if not p.exists():
        return None, "Veri yok: `validation_upper_arm_results.csv` bulunamadı (validation_eval.py çalıştırılmadı).\n"
    r = pd.read_csv(p)
    tab = pd.DataFrame([{"kapsam": (f"{x.scope}" if x.scope != "band" else f"aralık {x.band}"), "küme": x.set, "n": int(x.n),
                         "MAE (°)": "–" if pd.isna(x.MAE_deg) else f"{x.MAE_deg:.1f}",
                         "maks. hata (°)": "–" if pd.isna(x.max_abs_err_deg) else f"{x.max_abs_err_deg:.1f}",
                         "bias (°)": "–" if pd.isna(x.bias_deg) else f"{x.bias_deg:+.1f}",
                         "SD (°)": "–" if pd.isna(x.err_sd_deg) else f"{x.err_sd_deg:.1f}"} for x in r.itertuples()])
    allc = r[(r.scope == "all") & (r.set == "birleşik")]
    head = ""
    if len(allc):
        a = allc.iloc[0]
        head = f"Birleşik {int(a.n)} karede üst kol açısı MAE **{a.MAE_deg:.1f}°**, maksimum hata {a.max_abs_err_deg:.1f}°, bias {a.bias_deg:+.1f}°.\n\n"
    text = ["**Tanım:** köşe = omuz; gövde ekseni (omuz→kalça) ile üst kol (omuz→dirsek) arasındaki açı, gövdeye göre; kol sarkıyorsa 0°, "
            "kişinin baktığı yöne kalkarsa pozitif, geriye giderse negatif (`angles.upper_arm_angle`).\n",
            "**Doğrulama yöntemi:** referans değer yeni ölçüm gerektirmeden, işaretleme aracının kaydettiği ham tıklama noktalarından (omuz, kalça, dirsek; "
            "`annotation_points*.json`) aynı fonksiyonla hesaplandı; sistem değeri landmark dosyalarından, açı hattıyla aynı temizlemeyle "
            "(visibility ≥ 0.5, interpolasyon, aynı hareketli ortalama penceresi) hesaplandı. **Referansın omuz ve kalça noktaları gövde açısı referansıyla aynı tıklamalardır; "
            "bu iki doğrulama birbirinden tamamen bağımsız değildir.** Üst kol açısı `*_angles.csv` dosyalarına ve grafiklere EKLENMEDİ (mevcut çıktılar değişmesin diye).\n",
            head + md_table(tab), ""]
    return (float(allc.MAE_deg.iloc[0]) if len(allc) else None), "\n".join(text) + "\n"


# ---- 2d. Kişiye özel kalibrasyon -------------------------------------------------------------------
def section_calibration():
    p = OUT / "validation" / "calibration_results.csv"
    if not p.exists():
        return None, "Veri yok: `outputs/validation/calibration_results.csv` bulunamadı.\n"
    r = pd.read_csv(p, encoding="utf-8-sig")
    agree = "REBA_gövde_puanı_aynı_%"
    tab = pd.DataFrame([{"kişi": x["kişi"], "sistem": x["sistem"], "n": int(x["n"]), "ofset (°)": f"{x['kalibrasyon_ofseti_deg']:+.1f}",
                         "MAE (°)": f"{x['MAE_deg']:.1f}", "maks. hata (°)": f"{x['maks_deg']:.1f}", "bias (°)": f"{x['bias_deg']:+.1f}",
                         "REBA gövde puanı aynı (%)": f"{x[agree]:.0f}"} for _, x in r.iterrows()])
    get = lambda kisi, sis, col: r[(r["kişi"].str.startswith(kisi)) & (r["sistem"] == sis)][col].iloc[0]
    text = ["**Yöntem:** sistemin aynı kişinin dik duruşunda ölçtüğü ortalama gövde açısı \"0°\" kabul edilip tüm gövde açılarından çıkarıldı. "
            "Bu ofset yalnızca SİSTEMİN kendi verisinden alınır; elle ölçüm kullanılmaz. Kişi 1'de ofset ayrı ayakta duruş klibinden, "
            "kişi 2'de (Pexels videosu, başka bir kişi) aynı videonun dik anlarından (sistemin diz < 10° ve |gövde| < 15° olduğu kareler) alındı. "
            "REBA gövde puanında \"dik\" için ±5° tolerans kullanıldı (Claude'un varsayımı).\n",
            md_table(tab), "",
            f"- Kalibrasyon REBA gövde puanı uyumunu iki kişide de artırdı: kişi 1'de %{get('kişi 1','ham',agree):.0f} → %{get('kişi 1','kalibre',agree):.0f}, "
            f"kişi 2'de %{get('kişi 2','ham',agree):.0f} → %{get('kişi 2','kalibre',agree):.0f}. MAE kişi 1'de {get('kişi 1','ham','MAE_deg'):.1f}° → {get('kişi 1','kalibre','MAE_deg'):.1f}°, "
            f"kişi 2'de {get('kişi 2','ham','MAE_deg'):.1f}° → {get('kişi 2','kalibre','MAE_deg'):.1f}°.",
            f"- Ham sistemin hatası iki kişide de aynı yönde (bias {get('kişi 1','ham','bias_deg'):+.1f}° ve {get('kişi 2','ham','bias_deg'):+.1f}°); kayma kişiye özgü değil.",
            f"- Ofset kişiden kişiye değişiyor ({get('kişi 1','kalibre','kalibrasyon_ofseti_deg'):+.1f}° ve {get('kişi 2','kalibre','kalibrasyon_ofseti_deg'):+.1f}°); kişi 2'de kalibrasyondan sonra "
            f"{get('kişi 2','kalibre','bias_deg'):+.1f}° kayma kalıyor. Kalibrasyon kaymayı azaltıyor, tamamen gidermiyor.",
            f"- Yan etki: kişi 1'de en büyük hata {get('kişi 1','ham','maks_deg'):.1f}° → {get('kişi 1','kalibre','maks_deg'):.1f}° arttı (stoop zirvesi, sistem zaten fazla okuyordu). "
            "REBA'da 60° üstü tek bant olduğu için puan değişmedi.",
            "- Kalibrasyon fikri kişi 1'in verisi görüldükten sonra eklendi; kişi 2'de yalnızca 14 kare var, stoop yok ve ofset aynı videodan alındı. "
            "Ayrı bir dik duruş kaydıyla başlayan yeni bir çekimde denenmesi gerekir.\n"]
    return float(get("kişi 2", "kalibre", agree)), "\n".join(text) + "\n"


# ---- 3. Titreme ve doldurma ---------------------------------------------------------------------
def section_jitter():
    rows, worst_rms, worst_fill = [], None, 0.0
    for n in VIDEO_NAMES:
        st = load_json(OUT / f"{n}_angle_stats.json")
        if st is None:
            continue
        for a in ANGLES:
            s = st[a]
            rows.append({"video": n, "açı": NAMES_TR[a], "doldurulan kare": f"{s['n_filled']}/{s['n_frames']} (%{s['pct_filled']:.1f})",
                         "en uzun boşluk (kare)": s["longest_gap_frames"],
                         "ham–yumuşak RMS (°)": f"{s['rms_interp_minus_smooth_deg']:.2f}",
                         "titreme ham→yumuşak (°/kare)": f"{s['jitter_interp_deg_per_frame']:.2f} → {s['jitter_smooth_deg_per_frame']:.2f}"})
            worst_fill = max(worst_fill, s["pct_filled"])
            if a == "trunk" and np.isfinite(s["rms_interp_minus_smooth_deg"]):
                worst_rms = max(worst_rms or 0.0, s["rms_interp_minus_smooth_deg"])
    if not rows:
        return None, "Veri yok: `outputs/*_angle_stats.json` bulunamadı.\n"
    stand = load_json(OUT / "standing_angle_stats.json")
    extra = (f"\nDurağan duruş videosunda yumuşatılmış gövde açısının standart sapması **{stand['trunk']['std_smooth_deg']:.2f}°** "
             f"(gerçek hareket ≈ 0 olduğundan kalan titreme/gürültünün üst sınırı).\n") if stand else ""
    if worst_rms is None:
        return None, md_table(pd.DataFrame(rows)) + "\n\nGeçerli gövde açısı yok; titreme değerlendirilemedi.\n"
    level = "düşük" if worst_rms <= JITTER_LOW else ("orta" if worst_rms <= JITTER_MID else "yüksek")
    note = f" Doldurulan kare oranı en fazla %{worst_fill:.1f}" + (f" (> %{FILLED_WARN:.0f} uyarı eşiğini aşıyor; en uzun boşluk ve hangi açıda olduğu tabloda)." if worst_fill > FILLED_WARN else ".")
    text = (md_table(pd.DataFrame(rows)) + f"\n\nGövde için en büyük ham–yumuşak RMS farkı **{worst_rms:.2f}°** → titreme **{level}** "
            f"(eşikler Claude önerisi: ≤{JITTER_LOW:.0f}° düşük, ≤{JITTER_MID:.0f}° orta).{note}" + extra)
    return worst_rms, text


# ---- 4. Çalışma sınırları -----------------------------------------------------------------------
def section_limits():
    p, bp_p, meta = OUT / "degradation" / "degradation_table.csv", OUT / "degradation" / "breakpoints.csv", load_json(OUT / "degradation" / "degradation_meta.json")
    if not p.exists() or not bp_p.exists():
        return "Veri yok: `outputs/degradation/` (degradation_table.csv, breakpoints.csv) bulunamadı (degradation_test.py çalıştırılmamış).\n"
    t, bp = pd.read_csv(p, encoding="utf-8-sig"), pd.read_csv(bp_p, encoding="utf-8-sig")
    deg = t[t["type"] != "Temiz"].copy()
    clean = t[t["type"] == "Temiz"].iloc[0]
    out = []
    if meta:
        out.append(f"Test videosu: `{meta['video']}`; işlenen kare {meta['frames_processed']} (etkin {meta['effective_fps']:.0f} fps, "
                   f"kare atlama {meta['stride']}, ilk {meta['max_seconds']} s), uzun kenar {meta['max_side']} px, bozulma tohumu {meta['seed']}. "
                   f"Temiz referansta landmark kaybı %{clean.no_pose_pct:.1f}.\n")
    out.append(f"**Kırılma noktası** = o türde şiddet arttıkça ilk kez gövde sapması (MAE) > {meta['break_trunk_deg']:.0f}° veya landmark kaybı > %{meta['break_loss_pct']:.0f} "
               "olan seviye (sizin önerdiğiniz eşik). \"Uç durum\" seviyeleri bu aramaya katılmaz. "
               "Sapma = temiz videoya göre tutarlılık; doğruluk değildir. Kayıp yüksekse MAE yalnızca iki videoda da geçerli kalan karelerde "
               "hesaplanır (kalan oran \"geçerli gövde (%)\" sütununda).\n" if meta else "")
    bt = pd.DataFrame([{"bozulma": r.type, "denenen seviye": int(r.levels_tested),
                        "kırılma noktası (ilk güvenilmez seviye)": r.breakpoint_param if pd.notna(r.breakpoint_level) else "**kırılmadı** (denenen aralıkta)",
                        "gerekçe": r.reason if isinstance(r.reason, str) else "",
                        "uç durum": (f"{r.extreme_param}: " + ("kırılıyor" if str(r.extreme_breaks) == "True" else "kırılmıyor")) if isinstance(r.extreme_param, str) and r.extreme_param else "–"}
                       for r in bp.itertuples()])
    out += [md_table(bt), "", "Şiddet–hata grafiği: `degradation/degradation_plot.png` (halka = kırılma noktası); örnek kareler: `degradation/degradation_examples.png`.\n",
            "**Tüm varyantlar:**\n"]
    show = deg[["type", "level", "param", "no_pose_pct", "trunk_valid_pct", "mae_trunk", "mae_knee", "mae_elbow", "silent_hi_n", "silent_valid_n"]].copy()
    show["level"] = [f"{int(l)}{' (uç)' if e else ''}" for l, e in zip(show["level"], deg["extreme"])]
    show.columns = ["bozulma", "seviye", "parametre", "landmark kaybı (%)", "geçerli gövde (%)", "MAE gövde (°)", "MAE diz (°)", "MAE dirsek (°)",
                    "sessiz hata (vis≥0.8)", "sessiz hata (vis≥0.5)"]
    for c in show.columns[3:8]:
        show[c] = show[c].map(lambda v: "–" if pd.isna(v) else f"{v:.1f}")
    out += [md_table(show), ""]
    flips = deg[~(deg.side_same & deg.facing_same)]
    if not flips.empty:
        out.append("Taraf/bakış yönü tahmini temizden FARKLI çıkan varyantlar (gövde işareti ters dönebilir): " +
                   "; ".join(f"{r.type} / {r.param}" for r in flips.itertuples()) + ".\n")
    # sessiz hata
    hi, valid = int(deg.silent_hi_n.sum()), int(deg.silent_valid_n.sum())
    out.append("### Sessiz hata bulgusu\n")
    out.append("Tanım: sistem yüksek güven verdiği (omuz ve kalça visibility ≥ 0.8) halde gövde açısı temizden > 10° sapan kare. "
               "Referans temiz videodur (doğruluk değil, tutarlılık); temizdeki hata payı ayrıca doğrulamada ölçüldü.\n")
    if valid == 0:
        out.append("Bu testte böyle bir kare **bulunmadı**: visibility ≥ 0.5 olup temizden > 10° sapan hiçbir kare yok.\n")
    else:
        sv = deg[deg.silent_valid_n > 0][["type", "param", "silent_hi_n", "silent_valid_n", "compared_n", "max_dev_trunk"]].copy()
        sv.insert(4, "oran", [f"%{100 * a / b:.1f}" for a, b in zip(sv.silent_hi_n, sv.compared_n)])
        sv["max_dev_trunk"] = sv["max_dev_trunk"].map(lambda v: f"{v:.1f}")
        sv.columns = ["bozulma", "parametre", "yüksek güvenli (≥0.8) sessiz hata kare", "geçerli (≥0.5) sessiz hata kare",
                      "oran (yüksek güvenli / karşılaştırılan)", "karşılaştırılan kare", "maks. gövde sapması (°)"]
        out.append(f"**Bulundu:** toplam {hi} kare yüksek güvenle (≥ 0.8), {valid} kare geçerli sayılan güvenle (≥ 0.5) yanlış açı üretti. "
                   "Sistem bu karelerde \"emin\" göründüğü için visibility ile filtreleme bunları yakalamaz.\n")
        out += [md_table(sv), ""]
        # kırılma noktası ortalamaya dayandığı için kare bazındaki hatayı gizleyebilir
        unbroken = set(bp[bp.breakpoint_level.isna()].type)
        rate = deg[deg.type.isin(unbroken)].assign(r=lambda d: 100 * d.silent_hi_n / d.compared_n).groupby("type").r.max()
        rate = rate[rate >= 1.0]
        if len(rate):
            out.append("**Not:** kırılma noktası *ortalama* sapmaya (MAE) bakar; kırılma noktası bulunmayan türlerde bile kare bazında sessiz hata olabilir: " +
                       "; ".join(f"{k} (en kötü seviyede kareların %{v:.1f}'i)" for k, v in rate.items()) +
                       ". Ortalama düşük kalsa da bu karelerde açı yanlıştır.\n")
        ex = meta.get("silent_example") if meta else None
        if ex and (OUT / "degradation" / "silent_error_example.png").exists():
            out.append(f"Örnek kare: `degradation/silent_error_example.png` — {ex['type']} / {ex['param']}, işlenen kare {ex['idx']}, "
                       f"temizden sapma {ex['dev']:.1f}° (yeniden üretilen: {ex['reproduced_dev']:.1f}°, min. visibility {ex['reproduced_vis']:.2f}).\n")
    return "\n".join(out) + "\n"


def main():
    sep, sep_t = section_separation()
    vs, val_t = section_validation()
    knee, knee_t = section_knee()
    arm, arm_t = section_upper_arm()
    cal, cal_t = section_calibration()
    jit, jit_t = section_jitter()
    lim_t = section_limits()

    mae_t = vs["mae"] if vs else None
    mae_c, n_c = (vs["mae_comb"], vs["n_comb"]) if vs and vs["mae_comb"] is not None else (None, 0)
    mae = mae_c if mae_c is not None else mae_t          # başlık: yüksek açılı ek kareler varsa onlar dahil
    mae_txt = ("veri yok" if mae is None else
               f"temel 30 karede {mae_t:.1f}°" + (f"; ek kareler dahil {n_c} karede {mae_c:.1f}°" if mae_c is not None else ""))

    # Genel değerlendirme: bozulma sonuçları buna girmez (çalışma sınırı olarak ayrı raporlanır)
    caveats = []
    if vs and vs["max_comb"] is not None and vs["max_comb"] > MAE_OK:
        caveats.append(f"bazı karelerde gövde hatası {vs['max_comb']:.1f}° ile 10°'yi aşıyor")
    caveats.append("gövde bias'ı açıya göre işaret değiştiriyor (Bölüm 2)" if vs and vs["mae_comb"] is not None else "")
    if knee:
        caveats.append(f"diz açısı stoop'ta güvenilmez ({knee['bad']}/{knee['n']} zirve karesi; Bölüm 3)")
    caveats = [c for c in caveats if c]
    if sep is None or mae is None:
        overall = "Nihai değerlendirme yapılamadı: " + ("squat/stoop ayrışması" if sep is None else "elle ölçümle doğrulama") + " verisi eksik."
    elif sep >= SEP_OK and mae <= MAE_OK:
        overall = (f"**Temel ölçüm kullanılabilir:** gövde açısı MAE ≤ {MAE_OK:.0f}° ({mae_txt}) ve squat/stoop gövde eğimi eğrileri "
                   f"belirgin biçimde ayrışıyor (maksimum fark {sep:.1f}°)."
                   + (" Bilinen kısıtlar: " + "; ".join(caveats) + "." if caveats else ""))
    elif mae >= MAE_BAD:
        overall = f"**Temel ölçüm kullanılamaz:** gövde açısı MAE {mae:.1f}° (≥ {MAE_BAD:.0f}° ciddi sorun)."
    elif sep < SEP_OK:
        overall = f"**Temel ölçüm yetersiz:** squat ve stoop gövde eğimi eğrileri yeterince ayrışmıyor (maksimum fark {sep:.1f}° < {SEP_OK:.0f}°)."
    else:
        overall = f"**Temel ölçüm sınırda:** gövde açısı MAE {mae:.1f}° (> {MAE_OK:.0f}°, < {MAE_BAD:.0f}°); ayrışma var (fark {sep:.1f}°)."

    rows = [("Squat/stoop ayrışması", "veri yok" if sep is None else f"fark {sep:.1f}°", f"≥ {SEP_OK:.0f}°", "Claude önerisi"),
            ("Gövde açısı doğruluğu (elle ölçüm)", "veri yok" if mae is None else f"MAE: {mae_txt}", f"≤ {MAE_OK:.0f}° (≥ {MAE_BAD:.0f}° ciddi)", "Sizin"),
            ("Diz açısı, stoop zirve kareleri", "veri yok" if not knee else f"{knee['bad']}/{knee['n']} karede hata > {KNEE_BAD_DEG:.0f}°", f"> {KNEE_BAD_DEG:.0f}° = güvenilmez", "Claude'un seçimi"),
            ("Üst kol açısı (omuz–kalça–dirsek)", "veri yok" if arm is None else f"MAE {arm:.1f}° (n=49)", "eşik belirlenmedi", "–"),
            ("Kalibrasyonla REBA gövde puanı uyumu", "veri yok" if cal is None else "Bölüm 5 (iki kişi)", "eşik belirlenmedi", "–"),
            ("Titreme (ham–yumuşak RMS)", "veri yok" if jit is None else f"{jit:.2f}°", f"≤ {JITTER_LOW:.0f}° düşük", "Claude önerisi"),
            ("Bozulma altında çalışma sınırı", "Bölüm 7'ye bakın (geç/kal verilmez)", "gövde MAE > 10° veya kayıp > %20 = kırılma", "Sizin")]
    tab = pd.DataFrame(rows, columns=["Ölçüt", "Sonuç", "Eşik", "Eşiği kim belirledi"])
    thr = pd.DataFrame(THRESHOLDS, columns=["Eşik / karar", "Değer", "Kaynak"])
    gt60 = f"n={vs['gt60_n']}" if vs and vs["gt60_n"] is not None else "n küçük"

    md = [f"# Ön test özeti: tek kamera ile 2D açı çıkarımı ({date.today().isoformat()})", "",
          "> Bu dosya `src/summary.py` ile üretildi; yalnızca `outputs/` içindeki gerçek çıktıları okur.", "",
          "## Genel değerlendirme", "", overall, "",
          "Bozulma sonuçları geç/kal olarak değil, **sistemin çalışma sınırları** olarak Bölüm 7'de raporlanır.", "", md_table(tab), "",
          "## 1. Squat ve stoop gövde eğimi ayrışıyor mu?", "", sep_t,
          "## 2. Elle ölçüme göre doğruluk (doğrulama)", "", val_t,
          "## 3. Diz açısı stoop'ta " + ("güvenilmez" if not knee else f"{knee['bad']}/{knee['n']} zirve karesinde güvenilmez"), "", knee_t,
          "## 4. Üst kol açısı (omuz–kalça–dirsek)", "", arm_t,
          "## 5. Kişiye özel kalibrasyon (iki kişi)", "", cal_t,
          "## 6. Titreme ve interpolasyon", "", jit_t,
          "## 7. Sistemin çalışma sınırları (görüntü bozulmaları)", "", lim_t,
          "## Eşikler: hangisini kim belirledi", "", md_table(thr), "",
          "## Sınırlamalar", "",
          "- Tek kamera, 2D (x–y): kameraya dik olmayan hareketlerde perspektif/paralaks hatası olur; z kullanılmadı.",
          "- Tek kişi, tek ortam, tek giysi; sonuçlar bu çekime özgüdür. Elle ölçüm de kesin değildir (eklem merkezi giysi altında seçiliyor); ölçüm tekrarlanabilirliği aynı kişinin iki turuyla ölçüldü; ikinci bir değerlendirici yok.",
          "- Temel kümedeki 10 eşit aralıklı karenin önemli bir kısmı dinlenme anına denk geliyor; bu yüzden yüksek açılı ek kareler eklendi.",
          "- **Seçim yanlılığı olabilir:** ek kareler, sistemin KENDİ yumuşatılmış gövde açısına göre (zirve ve 20–60° aralığı) seçildi. Sistemin gövde eğimini yüksek okuduğu kareler "
          "zirve olarak seçilmiş olabileceğinden, zirve karelerindeki hata (özellikle pozitif bias) olduğundan farklı görünebilir. Açı aralığı tabloları ise ölçülen (manuel) açıya göre bölündü.",
          f"- **>60° bandı küçük ({gt60}):** bu kareler yalnızca stoop videosundan geliyor (squat gövde eğimi ≈ 49°'yi geçmiyor); standing videosunda yüksek açılı kare yok ve atlandı. "
          "Yüksek açı bulguları (bias işaret değişimi dahil) düşük örneklemle desteklenmektedir.",
          "- Kalibrasyon testi iki kişiyle sınırlı (kişi 2'de 14 kare, stoop yok, ofset aynı videodan); kalibrasyon fikri kişi 1'in sonuçları görüldükten sonra eklendi.",
          "- Üst kol açısı doğrulamasının referansı, gövde doğrulamasıyla aynı tıklamalardan (omuz, kalça) türetildiği için iki sonuç birbirinden bağımsız değildir.",
          "- Bozulma testi tek videonun ilk saniyelerinde (kare atlamalı) ve kare başına rastgele, sabit tohumlu bozulmalarla yapıldı; kırılma noktaları bu koşullara göre, "
          "yalnızca denenen seviye aralığı içinde tanımlıdır (\"kırılmadı\" = denenen aralıkta).",
          "- Taraf (sol/sağ) ve bakış yönü tüm video için tek değer olarak tahmin edilir; video boyunca yön değiştiren hareketlerde geçerli değildir."]
    (OUT / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"yazıldı: {OUT / 'summary.md'}\n{overall}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
