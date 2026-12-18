"""
scenario_table.py - Squat ve stoop'un en riskli adayı için aynı kullanıcı girdileriyle REBA senaryo tablosu.
Hesaplama kodu (reba.py, analysis.py) olduğu gibi kullanılır; bu betik yalnızca girdileri kurar ve tabloyu yazar.

Kare: uygulamanın varsayılanlarıyla 1. aday (analysis.risky_frames, kalibrasyon "en sakin dik bölüm").
Diz: gerçek duruşa göre sabit (stoop düz +0, squat çok bükülü +2).
Girdi setleri:
  a) yük yok, tekrar yok (diğer her şey varsayılan: tutuş iyi, boyun/bilek hayır)
  b) yük 5–10 kg (uygulamada 5 kg olarak aktarılır), tutuş orta, sık tekrar (> 4/dk -> aktivite +1)
  c) b + boyun öne eğik (> 20°)
Her set için kol sarkıyor (−1) kapalı ve açık iki satır; "program_onerisi" programın o karede −1'i önerip önermediği.

Çıktı: outputs/final/senaryo_squat_stoop.csv ve .md
Kullanım: .venv\\Scripts\\python scripts\\scenario_table.py
"""
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import analysis as an                      # noqa: E402
from common import find_video              # noqa: E402

OUT = ROOT / "outputs" / "final"
KNEE = {"squat": 2, "stoop": 0}
KNEE_TXT = {0: "düz", 1: "biraz bükülü", 2: "çok bükülü"}
SETS = {
    "a": ("yük yok, tekrar yok", {}),
    "b": ("yük 5–10 kg, tutuş orta, sık tekrar", {"load_kg": 5.0, "coupling": 1, "activity": 1}),
    "c": ("b + boyun öne eğik", {"load_kg": 5.0, "coupling": 1, "activity": 1, "neck_over20": True}),
}


def main():
    rows = []
    for name in ("squat", "stoop"):
        lm, meta, _ = an.load_or_extract(find_video(name))
        s = an.compute_series(lm, meta)
        off = an.calibration_auto(s, fps=meta["fps"])[0]
        f = an.risky_frames(s, off, n=3)[0]
        r = s.iloc[f]
        hang, _ = an.arm_hanging(lm, meta, f, float(r["trunk"] - off))
        for key, (desc, user) in SETS.items():
            for arm in (False, True):
                inp, o = an.frame_reba(r, off, {**user, "knee_add_user": KNEE[name], "arm_supported": arm})
                rows.append({
                    "video": name, "kare": f, "t_s": round(float(r["t_sec"]), 2),
                    "bel_deg": round(inp.trunk_deg, 1), "ust_kol_deg": round(inp.upper_arm_deg, 1),
                    "dirsek_deg": round(inp.elbow_deg, 1), "diz": KNEE_TXT[KNEE[name]],
                    "set": key, "girdiler": desc, "kol_sarkiyor_-1": "açık" if arm else "kapalı",
                    "program_onerisi": "var" if hang else "yok",
                    "bel": o["trunk"], "boyun": o["neck"], "bacak": o["legs"], "tablo_A": o["table_a"],
                    "yuk": o["load"], "A": o["score_a"],
                    "ust_kol": o["upper_arm"], "alt_kol": o["lower_arm"], "bilek": o["wrist"], "tablo_B": o["table_b"],
                    "tutus": o["coupling"], "B": o["score_b"], "C": o["score_c"], "aktivite": o["activity"],
                    "REBA": o["reba"], "risk": o["risk_level"], "onlem": o["action"],
                })
    df = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / "senaryo_squat_stoop.csv", index=False, encoding="utf-8-sig")
    print(df.drop(columns=["girdiler", "onlem", "t_s"]).to_string(index=False))


if __name__ == "__main__":
    main()
