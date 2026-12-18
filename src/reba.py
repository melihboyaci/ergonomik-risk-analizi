"""
reba.py - Yarı otomatik REBA (Rapid Entire Body Assessment) puanlaması.

Kaynak: Hignett, S., McAtamney, L. (2000). Rapid Entire Body Assessment (REBA). Applied Ergonomics, 31(2), 201-205.
Madde kuralları ve Tablo A/B/C değerleri, bu makaleyi kaynak gösteren Cornell Üniversitesi REBA slaytlarından
(A. Hedge, 2001, ergo.human.cornell.edu/Pub/AHquest/Cornell_REBA.pdf) metin olarak çıkarılıp karşılaştırıldı:
  * Tablo A: 60/60 hücre kaynakla aynı.
  * Tablo B: 36 hücreden 35'i aynı; ÜstKol=1, AltKol=1, Bilek=3 hücresi Cornell slaytında 3, ergo-plus REBA çalışma
    sayfasında (ve diğer kaynaklarda) 2 -> 18.12.2026'da 2'ye düzeltildi (DECISIONS.md, "Tablo B düzeltmesi").
  * Tablo C: Puan B = 1..11 sütunları (132 hücre) kaynakla aynı; Puan B = 12 sütunu PDF'ten okunamadı ->
    yaygın kullanılan değerler yazıldı, DECISIONS.md'de "doğrulanmalı".

Programın ÖLÇTÜĞÜ maddeler (rapor Tablo 3.3): gövde (kalibre açı), üst kol, alt kol, diz ek puanı (öneri).
Kalan her şey KULLANICI GİRDİSİ: boyun, bilek, dönme/yana eğilme, bacak dayanağı, yük/kuvvet, kavrama, aktivite,
üst kol düzeltmeleri. Diz ek puanı ayak bileği güvenilmezse önerilmez (None = "ölçülemedi"); kullanıcı onaylamalıdır.

Açı kuralları (sınır değerler dahil tarafa yazıldı, ör. 20° -> 0-20° bandı):
  Gövde   : |a| <= 5° dik (1) [±5° pay bu çalışmanın varsayımı]; 5 < a <= 20 veya -20 <= a < -5 -> 2;
            20 < a <= 60 veya a < -20 -> 3; a > 60 -> 4; dönme/yana eğilme +1
  Üst kol : -20 <= a <= 20 -> 1; 20 < a <= 45 veya a < -20 -> 2; 45 < a <= 90 -> 3; a > 90 -> 4;
            abdüksiyon/rotasyon +1, omuz kalkık +1, kol destekli/yerçekimi yardımlı -1 (en az 1)
  Alt kol : 60 <= a <= 100 -> 1, diğer -> 2   (a = dirsek fleksiyonu, 0° = kol düz)
  Diz     : 30 <= a <= 60 -> +1, a > 60 -> +2, a < 30 -> 0
"""
from dataclasses import asdict, dataclass, field

# ---------------------------------------------------------------- tablolar
# TABLE_A[gövde-1][boyun-1][bacak-1]   (gövde 1-5, boyun 1-3, bacak 1-4)
TABLE_A = [
    [[1, 2, 3, 4], [1, 2, 3, 4], [3, 3, 5, 6]],   # gövde 1
    [[2, 3, 4, 5], [3, 4, 5, 6], [4, 5, 6, 7]],   # gövde 2
    [[2, 4, 5, 6], [4, 5, 6, 7], [5, 6, 7, 8]],   # gövde 3
    [[3, 5, 6, 7], [5, 6, 7, 8], [6, 7, 8, 9]],   # gövde 4
    [[4, 6, 7, 8], [6, 7, 8, 9], [7, 8, 9, 9]],   # gövde 5
]
# TABLE_B[üst kol-1][alt kol-1][bilek-1]   (üst kol 1-6, alt kol 1-2, bilek 1-3)
TABLE_B = [
    [[1, 2, 2], [1, 2, 3]],   # üst kol 1  (alt kol 1, bilek 3 = 2: ergo-plus çalışma sayfası; Cornell slaytında 3 yazıyor, DECISIONS.md)
    [[1, 2, 3], [2, 3, 4]],   # üst kol 2
    [[3, 4, 5], [4, 5, 5]],   # üst kol 3
    [[4, 5, 5], [5, 6, 7]],   # üst kol 4
    [[6, 7, 8], [7, 8, 8]],   # üst kol 5
    [[7, 8, 8], [8, 9, 9]],   # üst kol 6
]
# TABLE_C[Puan A-1][Puan B-1]  (1-12 x 1-12); son sütun (Puan B = 12) DOĞRULANMALI
TABLE_C = [
    [1, 1, 1, 2, 3, 3, 4, 5, 6, 7, 7, 7],
    [1, 2, 2, 3, 4, 4, 5, 6, 6, 7, 7, 8],
    [2, 3, 3, 3, 4, 5, 6, 7, 7, 8, 8, 8],
    [3, 4, 4, 4, 5, 6, 7, 8, 8, 9, 9, 9],
    [4, 4, 4, 5, 6, 7, 8, 8, 9, 9, 9, 9],
    [6, 6, 6, 7, 8, 8, 9, 9, 10, 10, 10, 10],
    [7, 7, 7, 8, 9, 9, 9, 10, 10, 11, 11, 11],
    [8, 8, 8, 9, 10, 10, 10, 10, 10, 11, 11, 11],
    [9, 9, 9, 10, 10, 10, 11, 11, 11, 12, 12, 12],
    [10, 10, 10, 11, 11, 11, 11, 12, 12, 12, 12, 12],
    [11, 11, 11, 11, 12, 12, 12, 12, 12, 12, 12, 12],
    [12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12, 12],
]
UNVERIFIED_CELLS = ["Tablo C: Puan B = 12 sütunu (A = 1..12), kaynaktan okunamadı"]

# Risk düzeyi ve önlem (rapor Tablo 2.1; Hignett & McAtamney, 2000)
RISK_LEVELS = [  # (alt, üst, risk düzeyi, önlem)
    (1, 1, "İhmal edilebilir", "Gerekli değil"),
    (2, 3, "Düşük", "Gerekebilir"),
    (4, 7, "Orta", "Gerekli"),
    (8, 10, "Yüksek", "Yakın zamanda gerekli"),
    (11, 15, "Çok yüksek", "Hemen gerekli"),
]

UPRIGHT_TOL = 5.0          # gövde "dik" payı (±5°), bu çalışmanın varsayımı (rapor 3.6)
NEAR_DEG = 5.0             # bir açı bant sınırına bundan yakınsa "sınıra yakın"
TRUNK_LIMITS = (20.0, 60.0)
UPPER_ARM_LIMITS = (20.0, 45.0, 90.0)


# ---------------------------------------------------------------- madde puanları
def trunk_score(angle, twist=False):
    """Kalibre gövde açısından (öne +) gövde puanı (1-5)."""
    if abs(angle) <= UPRIGHT_TOL:
        s = 1
    elif angle > 60:
        s = 4
    elif angle > 20 or angle < -20:
        s = 3
    else:
        s = 2
    return s + int(bool(twist))


def neck_score(over20_or_extension, twist=False):
    """Boyun (kullanıcı): 0-20° fleksiyon -> 1; >20° fleksiyon veya ekstansiyon -> 2; dönme/yana eğilme +1."""
    return (2 if over20_or_extension else 1) + int(bool(twist))


def knee_add_suggestion(knee_deg, ankle_ok=True):
    """Diz ek puanı önerisi: 30-60° -> 1, >60° -> 2, <30° -> 0. Ayak bileği güvenilmezse ya da açı yoksa None."""
    if not ankle_ok or knee_deg is None or knee_deg != knee_deg:   # NaN kontrolü
        return None
    if knee_deg > 60:
        return 2
    return 1 if knee_deg >= 30 else 0


def legs_score(unilateral, knee_add):
    """Bacak: iki ayak/yürüme/oturma -> 1, tek ayak/dengesiz -> 2; + diz ek puanı (0/1/2)."""
    if knee_add is None:
        raise ValueError("Diz ek puanı ölçülemedi; kullanıcı onayı gerekli.")
    return (2 if unilateral else 1) + int(knee_add)


def upper_arm_score(angle, abducted=False, shoulder_raised=False, supported=False):
    """Üst kol (öne +): taban puan + düzeltmeler; sonuç 1-6 arasına kırpılır."""
    if angle > 90:
        s = 4
    elif angle > 45:
        s = 3
    elif angle > 20 or angle < -20:
        s = 2
    else:
        s = 1
    s += int(bool(abducted)) + int(bool(shoulder_raised)) - int(bool(supported))
    return max(1, min(6, s))


def lower_arm_score(elbow_flexion):
    """Alt kol: dirsek fleksiyonu 60-100° -> 1, diğer -> 2."""
    return 1 if 60 <= elbow_flexion <= 100 else 2


def wrist_score(over15, twisted=False):
    """Bilek (kullanıcı): 0-15° -> 1, >15° -> 2; sapma/dönme +1."""
    return (2 if over15 else 1) + int(bool(twisted))


def load_score(kg, shock=False):
    """Yük/kuvvet: <5 kg -> 0, 5-10 kg -> 1, >10 kg -> 2; ani/şok kuvvet +1."""
    s = 0 if kg < 5 else (1 if kg <= 10 else 2)
    return s + int(bool(shock))


def risk_level(score):
    for lo, hi, level, action in RISK_LEVELS:
        if lo <= score <= hi:
            return level, action
    raise ValueError(f"REBA puanı 1-15 dışında: {score}")


def near_boundary(value, limits, tol=NEAR_DEG):
    """Değer herhangi bir sınıra tol'den yakınsa o sınırı döndürür, değilse None."""
    if value is None or value != value:
        return None
    for lim in limits:
        if abs(value - lim) < tol:
            return lim
    return None


# ---------------------------------------------------------------- tam puanlama
@dataclass
class RebaInput:
    """Bir duruşun REBA girdileri. Açılar derece; None olan sistem açıları kullanıcı tarafından girilmelidir."""
    trunk_deg: float                  # KALİBRE gövde açısı (öne +)
    upper_arm_deg: float              # üst kol (gövdeye göre, öne +)
    elbow_deg: float                  # dirsek fleksiyonu (0 = düz)
    knee_deg: float = None            # diz fleksiyonu (öneri için)
    ankle_ok: bool = True             # ayak bileği güvenilir mi (vis >= 0,5 ve doldurulmamış)
    knee_add_user: int = None         # kullanıcının onayladığı/düzelttiği diz ek puanı (None = öneri kullanılır)
    trunk_twist: bool = False
    neck_over20: bool = False
    neck_twist: bool = False
    legs_unilateral: bool = False
    upper_arm_abducted: bool = False
    shoulder_raised: bool = False
    arm_supported: bool = False
    wrist_over15: bool = False
    wrist_twisted: bool = False
    load_kg: float = 0.0
    load_shock: bool = False
    coupling: int = 0                 # 0 iyi, 1 orta, 2 zayıf, 3 kabul edilemez
    activity: int = 0                 # statik / tekrar / hızlı büyük değişim: her biri +1 (0-3)
    notes: dict = field(default_factory=dict)


def score(inp: RebaInput):
    """Tüm madde puanlarını, A/B/C, toplam REBA puanını, risk düzeyini ve bayrakları döndürür (sözlük)."""
    if not 0 <= inp.coupling <= 3 or not 0 <= inp.activity <= 3:
        raise ValueError("kavrama 0-3, aktivite 0-3 olmalı")
    suggestion = knee_add_suggestion(inp.knee_deg, inp.ankle_ok)
    knee_add = inp.knee_add_user if inp.knee_add_user is not None else suggestion
    t = trunk_score(inp.trunk_deg, inp.trunk_twist)
    n = neck_score(inp.neck_over20, inp.neck_twist)
    lg = legs_score(inp.legs_unilateral, knee_add)
    ua = upper_arm_score(inp.upper_arm_deg, inp.upper_arm_abducted, inp.shoulder_raised, inp.arm_supported)
    la = lower_arm_score(inp.elbow_deg)
    w = wrist_score(inp.wrist_over15, inp.wrist_twisted)
    table_a = TABLE_A[t - 1][n - 1][lg - 1]
    table_b = TABLE_B[ua - 1][la - 1][w - 1]
    ld = load_score(inp.load_kg, inp.load_shock)
    score_a = table_a + ld
    score_b = table_b + inp.coupling
    score_c = TABLE_C[score_a - 1][score_b - 1]
    total = score_c + inp.activity
    level, action = risk_level(total)
    flags = []
    if suggestion is None:
        flags.append("diz ölçülemedi")
    b = near_boundary(inp.trunk_deg, TRUNK_LIMITS)
    if b is not None:
        flags.append(f"gövde sınıra yakın ({b:g}°)")
    b = near_boundary(inp.upper_arm_deg, UPPER_ARM_LIMITS)
    if b is not None:
        flags.append(f"üst kol sınıra yakın ({b:g}°)")
    used_unverified = (ua == 1 and la == 1 and w == 3) or score_b == 12
    return {"trunk": t, "neck": n, "legs": lg, "knee_add_suggested": suggestion, "knee_add_used": knee_add,
            "upper_arm": ua, "lower_arm": la, "wrist": w, "table_a": table_a, "load": ld, "score_a": score_a,
            "table_b": table_b, "coupling": inp.coupling, "score_b": score_b, "score_c": score_c,
            "activity": inp.activity, "reba": total, "risk_level": level, "action": action,
            "flags": flags, "uses_unverified_cell": used_unverified}


def score_dict(inp: RebaInput):
    """Girdi + çıktı tek düz sözlük (CSV/JSON dışa aktarımı için)."""
    d = {k: v for k, v in asdict(inp).items() if k != "notes"}
    out = score(inp)
    d.update({f"puan_{k}": (";".join(v) if isinstance(v, list) else v) for k, v in out.items()})
    return d
