# Senaryo tablosu: squat ve stoop, aynı kullanıcı girdileri

Betik: `scripts/scenario_table.py`. Ham tablo: `senaryo_squat_stoop.csv`. Hesaplama kodu (`reba.py`, `analysis.py`) değiştirilmedi.

**Kare:** her videoda uygulamanın varsayılanlarıyla seçilen 1. aday; dik duruş referansı "en sakin dik bölüm".

| Video | Kare | Bel | Üst kol | Dirsek | Diz (gerçek duruş) | Kol sarkıyor önerisi |
|---|---|---|---|---|---|---|
| squat | 573 (9,55 s) | 50,5° | 139,9° | 2,4° | çok bükülü (+2) | yok (kollar öne uzanmış) |
| stoop | 204 (3,40 s) | 105,8° | 103,6° | 14,5° | düz (+0) | var |

**Girdi setleri** (diğer her şey varsayılan: bilek hayır, gövde/boyun dönük değil, iki ayak üstünde):
- **a:** yük yok, tutuş iyi, tekrar yok.
- **b:** yük 5–10 kg (uygulamadaki gibi 5 kg olarak aktarılır), tutuş orta, sık tekrar (dakikada 4'ten fazla, aktivite +1).
- **c:** b + boyun öne eğik (> 20°).

"Kol −1" sütunu, üst kol puanından 1 düşülüp düşülmediğidir. Squat'ta program bu düzeltmeyi önermez; o satırlar yalnızca karşılaştırma içindir.

| Video | Set | Kol −1 | Bel | Boyun | Bacak | Tablo A | Yük | **A** | Üst kol | Alt kol | Bilek | Tablo B | Tutuş | **B** | **C** | Aktivite | **REBA** | Risk |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| squat | a | kapalı | 3 | 1 | 3 | 5 | 0 | **5** | 4 | 2 | 1 | 5 | 0 | **5** | **6** | 0 | **6** | Orta |
| squat | a | açık | 3 | 1 | 3 | 5 | 0 | **5** | 3 | 2 | 1 | 4 | 0 | **4** | **5** | 0 | **5** | Orta |
| squat | b | kapalı | 3 | 1 | 3 | 5 | 1 | **6** | 4 | 2 | 1 | 5 | 1 | **6** | **8** | 1 | **9** | Yüksek |
| squat | b | açık | 3 | 1 | 3 | 5 | 1 | **6** | 3 | 2 | 1 | 4 | 1 | **5** | **8** | 1 | **9** | Yüksek |
| squat | c | kapalı | 3 | 2 | 3 | 6 | 1 | **7** | 4 | 2 | 1 | 5 | 1 | **6** | **9** | 1 | **10** | Yüksek |
| squat | c | açık | 3 | 2 | 3 | 6 | 1 | **7** | 3 | 2 | 1 | 4 | 1 | **5** | **9** | 1 | **10** | Yüksek |
| stoop | a | kapalı | 4 | 1 | 1 | 3 | 0 | **3** | 4 | 2 | 1 | 5 | 0 | **5** | **4** | 0 | **4** | Orta |
| stoop | a | açık | 4 | 1 | 1 | 3 | 0 | **3** | 3 | 2 | 1 | 4 | 0 | **4** | **3** | 0 | **3** | Düşük |
| stoop | b | kapalı | 4 | 1 | 1 | 3 | 1 | **4** | 4 | 2 | 1 | 5 | 1 | **6** | **6** | 1 | **7** | Orta |
| stoop | b | açık | 4 | 1 | 1 | 3 | 1 | **4** | 3 | 2 | 1 | 4 | 1 | **5** | **5** | 1 | **6** | Orta |
| stoop | c | kapalı | 4 | 2 | 1 | 5 | 1 | **6** | 4 | 2 | 1 | 5 | 1 | **6** | **8** | 1 | **9** | Yüksek |
| stoop | c | açık | 4 | 2 | 1 | 5 | 1 | **6** | 3 | 2 | 1 | 4 | 1 | **5** | **8** | 1 | **9** | Yüksek |

**Özet (kol −1 düzeltmesi her videoda programın önerdiği gibi: squat'ta kapalı, stoop'ta açık):**

| Set | Squat | Stoop |
|---|---|---|
| a | 6 Orta | 3 Düşük |
| b | 9 Yüksek | 6 Orta |
| c | 10 Yüksek | 9 Yüksek |

**Tek cümle:** Aynı girdilerle her sette squat'ın puanı daha yüksek çıkıyor: stoop'ta bel daha eğik (bel 4'e karşı 3), ama squat'ta dizlerin çok bükülü olması bacak puanını 1'den 3'e çıkarıyor ve Tablo A'yı 3'ten 5'e taşıyor; buna stoop'taki kol sarkıyor (−1) düzeltmesi de ekleniyor.

Notlar:
- Fark c setinde 1 puana iniyor. Boyun 2 olunca stoop'un Tablo A değeri 3'ten 5'e (+2), squat'ınki 5'ten 6'ya (+1) çıkıyor.
- Squat'ta b ve c setlerinde kol −1 sonucu değiştirmiyor: B 6'dan 5'e inse de Tablo C'de aynı hücre değerine düşüyor.
- Hiçbir satır, Tablo B/C'nin "doğrulanmalı" hücrelerini kullanmıyor (DECISIONS.md).
