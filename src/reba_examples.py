"""
reba_examples.py - Elle hesaplanmış örnek duruşlar (test ve ekip karşılaştırması için).

Her örnekte beklenen değerler Tablo A/B/C'den ELLE okundu (hesap satırları yorumda). Hiçbir örnek
"doğrulanmalı" hücreleri (Tablo B ÜK1-AK1-B3, Tablo C Puan B = 12) kullanmaz; böylece testler yalnızca
kaynakla doğrulanmış hücrelere dayanır.
"""
from reba import RebaInput

# (ad, açıklama, girdi, beklenen {madde: puan})
EXAMPLES = [
    ("E1", "Dik duruş, hafif el işi",
     RebaInput(trunk_deg=2, upper_arm_deg=10, elbow_deg=80, knee_deg=10),
     # gövde 1, boyun 1, bacak 1 -> A tablo 1; yük 0 -> A 1 | ÜK 1, AK 1, bilek 1 -> B tablo 1; kavrama 0 -> B 1
     # C[1][1] = 1; aktivite 0 -> 1
     dict(trunk=1, neck=1, legs=1, upper_arm=1, lower_arm=1, wrist=1, table_a=1, score_a=1, table_b=1,
          score_b=1, score_c=1, reba=1, risk_level="İhmal edilebilir")),
    ("E2", "Çömelerek 7 kg kutu kaldırma, dakikada >4 tekrar",
     RebaInput(trunk_deg=40, upper_arm_deg=30, elbow_deg=50, knee_deg=90, load_kg=7, coupling=1, activity=1),
     # gövde 3, boyun 1, bacak 1+2=3 -> A[3][1][3]=5; yük 1 -> A 6 | ÜK 2, AK 2, bilek 1 -> B[2][2][1]=2; kavrama 1 -> 3
     # C[6][3] = 6; +1 -> 7
     dict(trunk=3, neck=1, legs=3, upper_arm=2, lower_arm=2, wrist=1, table_a=5, score_a=6, table_b=2,
          score_b=3, score_c=6, reba=7, risk_level="Orta")),
    ("E3", "Belden eğilip yerden 12 kg alma (ani kuvvet)",
     RebaInput(trunk_deg=95, upper_arm_deg=100, elbow_deg=20, knee_deg=15, neck_over20=True, wrist_over15=True,
               load_kg=12, load_shock=True, coupling=2, activity=1),
     # gövde 4, boyun 2, bacak 1 -> A[4][2][1]=5; yük 2+1=3 -> 8 | ÜK 4, AK 2, bilek 2 -> B[4][2][2]=6; kavrama 2 -> 8
     # C[8][8] = 10; +1 -> 11
     dict(trunk=4, neck=2, legs=1, upper_arm=4, lower_arm=2, wrist=2, table_a=5, score_a=8, table_b=6,
          score_b=8, score_c=10, reba=11, risk_level="Çok yüksek")),
    ("E4", "Tek ayak üstünde yukarıdaki rafa uzanma",
     RebaInput(trunk_deg=-10, upper_arm_deg=120, elbow_deg=30, knee_deg=0, neck_over20=True, neck_twist=True,
               legs_unilateral=True, shoulder_raised=True, wrist_over15=True, wrist_twisted=True, load_kg=3),
     # gövde 2 (geriye 5-20°), boyun 2+1=3, bacak 2 -> A[2][3][2]=5; yük 0 -> 5
     # ÜK 4+1=5, AK 2, bilek 2+1=3 -> B[5][2][3]=8; kavrama 0 -> 8 | C[5][8] = 8; aktivite 0 -> 8
     dict(trunk=2, neck=3, legs=2, upper_arm=5, lower_arm=2, wrist=3, table_a=5, score_a=5, table_b=8,
          score_b=8, score_c=8, reba=8, risk_level="Yüksek")),
    ("E5", "Masa başı, kol destekli, uzun süre sabit",
     RebaInput(trunk_deg=15, upper_arm_deg=25, elbow_deg=90, knee_deg=10, arm_supported=True, activity=1),
     # gövde 2, boyun 1, bacak 1 -> A[2][1][1]=2 | ÜK 2-1=1, AK 1, bilek 1 -> B 1 | C[2][1] = 1; +1 -> 2
     dict(trunk=2, neck=1, legs=1, upper_arm=1, lower_arm=1, wrist=1, table_a=2, score_a=2, table_b=1,
          score_b=1, score_c=1, reba=2, risk_level="Düşük")),
    ("E6", "Gövde dönerek 6 kg taşıma, kol yana açık",
     RebaInput(trunk_deg=30, upper_arm_deg=60, elbow_deg=110, knee_deg=40, trunk_twist=True, neck_twist=True,
               upper_arm_abducted=True, load_kg=6, coupling=1),
     # gövde 3+1=4, boyun 1+1=2, bacak 1+1=2 -> A[4][2][2]=6; yük 1 -> 7
     # ÜK 3+1=4, AK 2, bilek 1 -> B[4][2][1]=5; kavrama 1 -> 6 | C[7][6] = 9
     dict(trunk=4, neck=2, legs=2, upper_arm=4, lower_arm=2, wrist=1, table_a=6, score_a=7, table_b=5,
          score_b=6, score_c=9, reba=9, risk_level="Yüksek")),
    ("E7", "Sınır durumu: gövde tam 20°, üst kol tam 45°",
     RebaInput(trunk_deg=20, upper_arm_deg=45, elbow_deg=100, knee_deg=0),
     # gövde 2 (20° dahil), bacak 1 -> A[2][1][1]=2 | ÜK 2 (45° dahil), AK 1 (100° dahil), bilek 1 -> B[2][1][1]=1
     # C[2][1] = 1
     dict(trunk=2, neck=1, legs=1, upper_arm=2, lower_arm=1, wrist=1, table_a=2, score_a=2, table_b=1,
          score_b=1, score_c=1, reba=1, risk_level="İhmal edilebilir")),
    ("E8", "Diz ölçülemedi, kullanıcı +2 onayladı (derin eğilme)",
     RebaInput(trunk_deg=70, upper_arm_deg=0, elbow_deg=10, knee_deg=40, ankle_ok=False, knee_add_user=2,
               neck_over20=True),
     # gövde 4, boyun 2, bacak 1+2=3 -> A[4][2][3]=7 | ÜK 1, AK 2, bilek 1 -> B[1][2][1]=1 | C[7][1] = 7
     dict(trunk=4, neck=2, legs=3, upper_arm=1, lower_arm=2, wrist=1, table_a=7, score_a=7, table_b=1,
          score_b=1, score_c=7, reba=7, risk_level="Orta")),
    ("E9", "En ağır duruş: dönmeli derin eğilme, tek ayak, ağır yük",
     RebaInput(trunk_deg=85, upper_arm_deg=100, elbow_deg=120, knee_deg=80, trunk_twist=True, neck_over20=True,
               neck_twist=True, legs_unilateral=True, upper_arm_abducted=True, shoulder_raised=True,
               wrist_over15=True, wrist_twisted=True, load_kg=20, load_shock=True, coupling=2, activity=3),
     # gövde 4+1=5, boyun 3, bacak 2+2=4 -> A[5][3][4]=9; yük 3 -> 12
     # ÜK 4+2=6, AK 2, bilek 3 -> B[6][2][3]=9; kavrama 2 -> 11 | C[12][11] = 12; +3 -> 15
     dict(trunk=5, neck=3, legs=4, upper_arm=6, lower_arm=2, wrist=3, table_a=9, score_a=12, table_b=9,
          score_b=11, score_c=12, reba=15, risk_level="Çok yüksek")),
]
