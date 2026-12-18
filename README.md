# Yarı Otomatik REBA ve Standart Zaman Sistemi

Tek telefon kamerasıyla yandan çekilen videodan eklem açılarını çıkarır (MediaPipe), REBA ergonomik risk puanını yarı otomatik hesaplar ve iş etüdü için standart zamanı önerir. Disiplinlerarası Mühendislik Projesi, Pamukkale Üniversitesi Bilgisayar Mühendisliği, 2026.

- Program **gövde, üst kol ve alt kol** açılarını ölçer ve **diz** ek puanını önerir.
- **Boyun, bilek, yük, kavrama, aktivite** ve düzeltme maddelerini kullanıcı girer.
- Diz, ayak bileği güvenilir görünmüyorsa önerilmez; kullanıcı girmek zorundadır.

## Kurulum (Windows, Python 3.13)

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

Depoya girmeyen iki dosya grubu elle konmalı:

- `models/pose_landmarker_full.task`: MediaPipe Pose Landmarker (full) modeli: https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task
- `videos/`: `standing.mp4`, `squat.mp4`, `stoop.mp4` (ön test videoları) ya da kendi videolarınız. Kişi tam yandan, tüm vücut kadrajda, sabit kamerayla çekilmeli.

## Uygulamayı başlatma

```powershell
.venv\Scripts\streamlit run app/app.py
```

Tarayıcıda `http://localhost:8501` açılır. Arayüz sunum için sadedir: üstte adım göstergesi, her ekranın başında tek cümlelik açıklama, tek renk sistemi (yeşil, sarı, turuncu, kırmızı = madde puanı 1–4; risk kelimeleri yalnızca toplam REBA kartında). Adres çubuğundan da açılabilir, örneğin `?adim=risk&video=stoop.mp4`.

| Adım | Ne gösterir |
|---|---|
| Açılış | Başlık ve "Başla" düğmesi, stoop'un en riskli anı (uygulamanın hesabıyla), elle değerlendirme–bu araç karşılaştırması, ön test sayıları (kaynaklarıyla), nasıl çalıştığı, kullanım alanları, dürüst not |
| 1 Video seç | Video listesi; kişi yandan ve tam boy çekilmiş olmalı |
| 2 Duruşa bak | İskeletli kare (bel çizgisi bel puanının renginde), oynat düğmesi; bel, kol ve diz kartları (etiket ve "puan X/4"); renkli zaman şeridi; "zamanın %X'i belini 20°'den fazla eğerek" cümlesi |
| 3 Risk puanı | Programın seçtiği en riskli an (en fazla 3 aday); tek tıklık sorular (yük, tutuş, diz, boyun, bilek, tekrar; öne eğilip kol sarkıyorsa −1 önerisi); büyük REBA kartı; puan ayrıntısı ve A/B/C tabloları açılır bölümde |
| 4 İş süresi | Bulunan tekrarlar zaman şeridinde numaralı (son tekrar "eksik çevrim", ortalamaya girmez); çalışma hızı ve mola payı; ölçülen → standart süre ve eğik geçen süre |
| Zor koşullar | Sis, yağmur, karanlık, bulanıklık, gürültü, engel kaydırıcıları; temiz ve bozuk kare yan yana; "doğru görüyor / göremiyor / sessiz hata" |

- **Gelişmiş ayarlar** kenar çubuğundadır (sol üstteki » ile açılır): dik duruş referansı (kalibrasyon) yöntemi, yüz bulanıklaştırma, aday sayısı, tekrar bulma eşikleri (video yükleme bu yayın dalında kapalıdır). Varsayılanlarla her şey çalışır.
- **Dik duruş referansı varsayılanı "en sakin dik bölüm":** açının en az değiştiği, |açı| < 15° olan 1 s'lik aralık. Squat −6,4°, stoop −5,6°, standing −6,0° bulur (ön rapordaki değer −6,12°). Bulunamazsa düzeltme kapalı kalır ve ekranda yazar.
- **Poz çıkarımı önbelleklenir.** Ön testte işlenmiş videolar `outputs/` altından salt okunur kullanılır; yeni videolar ilk açılışta birkaç dakika işlenir ve `app_cache/` altına yazılır.
- **Sonuçlar** "Sonucu kaydet" düğmeleriyle `outputs/final/uygulama/` altına CSV ve JSON olarak yazılır.

## Demo adımları (sunum)

1. **Açılış sayfasında aracı anlatın, "Başla"ya basın → Video seç → stoop.**
2. **Duruşa bak:** "Oynat" ile videoyu oynatın; kişi eğildikçe bel çizgisi yeşilden kırmızıya döner, zaman şeridindeki işaret ilerler. Durdurup bel 100° civarındaki bir ana gelin.
3. **Risk puanı:** En riskli anda diz ölçülemediği için sonuç kartı yanıt bekler. "Dizler bükülü mü?" sorusunu "Çok bükülü" diye yanıtlayın: REBA 7. "Kişi öne eğilmiş, kol sarkıyor (−1)" program önerisi olarak işaretlidir; kaldırınca puan 8 olur ve kart turuncuya döner. "Puan nasıl hesaplandı?" bölümünde A/B/C tablolarını gösterin.
4. **Video seç → squat → İş süresi:** 4 tekrar bulunur, 3 tam çevrim ortalamaya alınır; sonuncu "eksik çevrim" olarak işaretlidir. Ölçülen süre 6,8 s (belin eğik geçen kısmı 2,9 s). Çalışma hızını 110 yapın, standart süre güncellenir.
5. **Zor koşullar (squat):** Duruşa bak'ta 168. kare civarına gelin (ya da `?adim=zor&video=squat.mp4&kare=168`). Yağmur "Çok" → "Program yanılıyor ama emin görünüyor — sessiz hata".

Ekran görüntüleri ve her ekranın tek cümlelik açıklaması: `outputs/final/figures/ui/` (`NOTLAR.md`). Eski sekmeli arayüzün görüntüleri `outputs/final/figures/ekran_*.png` olarak duruyor.

## Betikler

```powershell
.venv\Scripts\python src\reba_eval.py                       # reba_ornekler.csv, reba_uyum.csv
.venv\Scripts\python src\final_figures.py                   # grafikler, cevrimler.csv, bant_sureleri.csv
.venv\Scripts\python scripts\export_comparison_frames.py squat stoop   # kör değerlendirme kareleri + boş form
.venv\Scripts\python scripts\compare_reba.py --form outputs\final\karsilastirma\reba_formu.csv --program outputs\final\uygulama\*_reba.csv --program-ozet outputs\final\uygulama\*_ozet.json
.venv\Scripts\python scripts\app_screenshots.py             # uygulama 8601 portunda çalışırken; figures/ui/
```

Uygulamayı ekran görüntüsü için 8601 portunda başlatmak: `.venv\Scripts\streamlit run app/app.py --server.port 8601 --server.headless true`.

## Karşılaştırma deneyi (rapor 5.2)

1. `export_comparison_frames.py` ile kareler ve boş form üretilir (`outputs/final/karsilastirma/`).
2. Değerlendirici, programın sonucunu görmeden formu REBA çalışma sayfasıyla doldurur. Başlangıç ve bitiş saatini de yazar.
3. Aynı videolar uygulamada değerlendirilir ve kaydedilir. Önce **Gelişmiş → kalibrasyon "Ayrı dik duruş videosu"** ve **aday an sayısı 4** seçilir ki program aynı kareleri seçsin; sonra Risk puanı ekranında dört aday yanıtlanıp "Sonucu kaydet"e basılır. Süre, ekran ilk açıldığında başlar.
4. `compare_reba.py` madde uyumunu, toplam puan farkını, risk düzeyi uyumunu ve harcanan süreyi çıkarır.

## Doğrulama

```powershell
.venv\Scripts\python -m pytest
```

Testlerin kapsamı:
- REBA: 9 elle hesaplanmış duruş, bant sınırları, tablolar.
- Standart zaman: squat'ta 4 ve stoop'ta 6 çevrim, GZ/NZ/SZ formülü.
- Varsayılan kalibrasyon: bulunan düzeltme ön rapordaki değere yakın, hareketsiz dik kareler dik görünüyor.
- Uygulama: her adım squat ve stoop ile açılıyor, arayüzde teknik terim yok, ana sonuçlar ekranda (Streamlit AppTest).
- Karşılaştırma araçları.

Video ya da ön test çıktısı olmayan ortamda ilgili testler atlanır.

## Klasörler

| Yol | İçerik |
|---|---|
| `src/` | Ön test betikleri (değiştirilmedi) + `reba.py`, `standard_time.py`, `analysis.py`, `reba_eval.py`, `final_figures.py` |
| `app/app.py` | Streamlit uygulaması |
| `scripts/` | Karşılaştırma deneyi ve ekran görüntüsü araçları |
| `tests/` | pytest testleri |
| `outputs/final/` | Final çıktıları ve `sonuclar.md` |
| `DECISIONS.md` | Belirsiz durumlarda verilen kararlar ve **doğrulanması gereken** maddeler |
| `rapor/` | Vize ön raporu |

Kaynak: Hignett, S., & McAtamney, L. (2000). Rapid Entire Body Assessment (REBA). *Applied Ergonomics*, 31(2), 201–205.
