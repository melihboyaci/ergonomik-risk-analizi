# Final sonuçları (özet)

Her sayının hangi dosyadan geldiği parantez içinde. Tüm sayılar bu depodaki betikler çalıştırılarak üretildi; ön test sonuçları (outputs/ altındaki diğer dosyalar) değiştirilmedi. Kalibrasyon ofseti her yerde rapordaki yöntemle, standing videosunun ortalamasından alındı: **−6,12°**.

## 1. REBA puanlaması

- **Tablolar:** Tablo A 60/60, Tablo B 36/36 (ergo-plus çalışma sayfasıyla; bir hücre Cornell slaytından farklı, 18.12.2026'da 3'ten 2'ye düzeltildi), Tablo C 132/144 hücre kaynakla (Cornell REBA slaytları, Hignett & McAtamney 2000) birebir aynı. Kalan 12 hücre "doğrulanmalı" (DECISIONS.md).
- **Elle hesaplanmış 9 örnek duruşun** hepsinde madde, A, B, C ve toplam puanlar program çıktısıyla aynı (tests/test_reba.py; örnekler: reba_ornekler.csv). Toplam puanlar 1, 7, 11, 8, 2, 9, 1, 7 ve 15; beş risk düzeyinin hepsi örneklerde var.
- **49 doğrulama karesinde program/elle puan uyumu** (reba_uyum_kol.csv, betik scripts/reba_uyum_kol.py; diğer maddeler sabit).
  - Güncelleme (17.12.2026): "kişi öne eğilmiş, kol sarkıyor (−1)" önerisi eklendi. Program bunu 7 karede veriyor; hepsi stoop'ta, bel 60°'nin üstünde (kare 145, 204, 968, 1428, 1838, 1880, 2286).
  - Aşağıdaki tabloda bu karelerde −1 hem elle hem program puanına uygulandı, çünkü değerlendirici aynı görüntüde kolun sarktığını görür.

| Madde | Kalibresiz: aynı | Kalibreli: aynı | ±1 içinde |
|---|---|---|---|
| Gövde | 29/49 (%59) | 49/49 (%100) | 49/49 |
| Üst kol | 41/49 (%84) | 41/49 (%84) | 49/49 |
| Alt kol | 49/49 (%100) | 49/49 (%100) | 49/49 |
| Toplam (boyun, bacak, bilek, yük, kavrama, aktivite sabit) | 43/49 (%88) | 44/49 (%90) | 49/49 |

  - **Önceki değerler (düzeltme yokken):** yalnızca kalibresiz toplam değişti, 44/49'dan 43/49'a indi. Diğer hücreler aynı. Eski tablo: reba_uyum.csv.
  - **Yalnızca program düzeltirse** (elle değerlendirici −1 uygulamazsa) uyum düşüyor:
    - üst kol 34/49 (%69)
    - kalibreli toplam 39/49 (%80)
    - farklı çıkan 10 karenin hepsinde program puanı düşük.
    - Bu yüzden karşılaştırma deneyinde değerlendiriciye bu düzeltme ayrıca sorulmalı.
  - Kalibrasyonsuz gövdede farklı çıkan 20 karenin 18'inde program puanı yüksek (dik duranı geriye eğik ölçüyor). Kalibrasyon yalnızca gövdeyi etkiler.
  - Kalibreli toplamda farklı çıkan 5 karenin hepsinde program puanı 1 düşük; nedeni üst kol puanı (8 karede program düşük).
  - Bu oranlar raporla tutarlı (gövde 29/49 → 49/49, üst kol 41/49).
  - Gövdede %100 uyumun büyük kısmı ±5° "dik" varsayımına bağlı (rapor 4.3).

## 2. Standart zaman

Çevrim önerisi, kalibre gövde eğrisinden (cevrimler.csv, figures/cevrim_tespiti.png):

| Video | Beklenen | Önerilen çevrim | Ortalama eğik geçen süre | En kısa – en uzun (eğik) |
|---|---|---|---|---|
| squat | 4 | **4** | 2,87 s (std 0,25) | 2,60 – 3,18 s |
| stoop | 6 | **6** | 2,39 s (std 0,28) | 1,97 – 2,80 s |

- **Güncelleme (18.12.2026): çevrim tanımı düzeltildi.** Yukarıdaki süreler artık "eğik geçen süre"dir (eski çevrim süresi). Çevrim süresi (GZ) = bir tekrarın başlangıcından sonrakinin başlangıcına, son tekrar kendi bitişine kadar: **squat ortalama 6,79 s** (3 tam çevrim, sd 0,05 s; eski 2,87 s), **stoop 6,89 s** (5 tam çevrim, sd 0,70 s; eski 2,39 s). Son tekrar eksik çevrim sayılır ve ortalamaya girmez (DECISIONS.md "Çevrim tanımı düzeltmesi"; tablo: cevrim_tanimi_karsilastirma.md; cevrimler.csv'de `gz_s`, `egik_s` ve `tam` ayrı).
- Belirginlik eşiği 10°, 20° ve 30° olduğunda da çevrim sayısı değişmiyor (tests/test_standard_time.py).
- NZ ve SZ, R ve a kullanıcı girdisi olduğu için burada raporlanmadı; formül testle doğrulandı.

**Gövdenin REBA bantlarında geçen süre** (bant_sureleri.csv, figures/bant_suresi.png; videonun tamamı):

| Video | Dik (±5°) | 5–20° | 20–60° | >60° |
|---|---|---|---|---|
| squat | %51,5 | %9,5 | %39,1 | %0 |
| stoop | %53,0 | %10,3 | %13,6 | %23,1 |

Not: Rapordaki "stoop karelerinin %21'i 60°'yi aşıyor" değeri kalibresiz gövde açısına aittir. Buradaki %23,1 kalibre açıdandır, çelişki değildir.

## 3. Uygulama

- **Dört sekme** squat ve stoop ile hatasız açılıyor (tests/test_app.py, Streamlit AppTest). Ekran görüntüleri: figures/ekran_1_analiz.png … ekran_4_dayaniklilik.png.
- **Riskli kare seçimi:** stoop'ta seçilen kareler 204, 968, 1880, 2286. Bunlar rapordaki gövde zirve kareleri; 4 karenin 3'ünde ayak bileği güveni 0,5'in altında (0,39 / 0,49 / 0,30). Uygulama bu karelerde diz önermiyor, kullanıcıdan istiyor. Güvenin 0,72 olduğu 968. karede +1 öneriyor (diz 49,3°); rapora göre bu karede ayak bileği noktası yanlış yerde, öneri kullanıcı onayına bağlı.
- **Sessiz hata örneği** (sessiz_hata.json, figures/sessiz_hata.png ve ekran_4):
  - Ortam: squat, kare 168, şiddetli yağmur (RandomRain torrential, seed 42).
  - Temiz karede gövde 42,0° (güven 1,00), bozuk karede 22,2° (güven 0,99), fark 19,8°.
  - Program yüksek güvenle yanlış ölçüyor.
- **Kalibrasyon uyarısı:** squat ve stoop klipleri hareketin ortasında başlıyor. Varsayılan "ilk 3 s" ortalaması 12,0° ve 19,2° çıkıyor; uygulama bunu uyarıyla bildiriyor. "En sakin dik bölüm" seçeneği −6,4° ve −5,7° buluyor, ayrı standing videosu −6,12° veriyor.

**Güncelleme (17.12.2026), sade arayüz:**
- Uygulamanın varsayılan kalibrasyonu "en sakin dik bölüm" oldu (1 s'lik pencere; ayrıntı DECISIONS.md).
- Bulduğu değerler: squat −6,35°, stoop −5,59°, standing −6,05°. Ön rapordaki değer −6,12°'dir (tests/test_calibration.py).
- Eski varsayılan (ilk 3 s) squat'ta +12,0° buluyordu; bu yüzden dik duran karelerde bel −19° görünüyordu.
- Yeni ekran görüntüleri ve notları: figures/ui/. Yukarıdaki diğer sayılar değişmedi; hepsi standing ofsetiyle (−6,12°) hesaplandı.

## 4. Karşılaştırma deneyi

- **Henüz sonuç yok.** Kör değerlendirme malzemesi üretildi:
  - karsilastirma/kareler/: squat 4 kare, stoop 4 kare; iskeletsiz, yüzler bulanık
  - karsilastirma/reba_formu.csv: boş form
- compare_reba.py yalnızca yapay test verisiyle denendi (tests/test_comparison.py). Gerçek uyum ve süre karşılaştırması form doldurulduktan sonra çalıştırılmalı.

## 5. Testler

Tüm testler: `python -m pytest`. Son çalıştırma (17.12.2026): **85 test geçti** (bu depoda). Önceki 63 testlik sürüm, ayrıca temiz bir klonda da çalıştırılmıştı (yeni sanal ortam, ön test çıktıları olmadan, poz çıkarımı sıfırdan). Temiz kurulumda squat 4, stoop 6 çevrim ve squat ortalama GZ 2,87 s aynı çıktı.

## Sınırlar

- Doğrulama tek kişide ve tek çekim ortamında yapıldı (49 kare). Kalibrasyonun ikinci kişide denenmesi 14 karedir ve bu final analizine alınmadı.
- Diz hâlâ güvenilmez. Boyun ve bilek ölçülmüyor; kullanıcı giriyor.
- Program ile elle tam REBA karşılaştırması (rapor 5.2) yapılmadı. Araçlar hazır.
