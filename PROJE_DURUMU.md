# Proje durumu (18.12.2026)

Disiplinlerarası Mühendislik Projesi, Pamukkale Üniversitesi Bilgisayar Mühendisliği, Denizli. Sunum: **23 Aralık 2026**.
Ekip: Melih Boyacı (22253073), Berke Çakıroğlu (21253053), Berke Erdoğdu (19253012).

## 1. Proje ne yapıyor?

Tek bir telefon kamerasıyla **yandan** çekilmiş videodan, MediaPipe ile eklem açılarını çıkarır. Bu açılardan:
- **REBA** ergonomik risk puanını **yarı otomatik** hesaplar (program gövde, üst kol, alt kol açısını ölçer ve diz için öneri verir; boyun, bilek, yük, tutuş, tekrar gibi maddeleri kullanıcı girer),
- iş etüdü için **standart süreyi** hesaplar (tekrarları bulur, ölçülen süre → çalışma hızı ve mola payıyla standart süre).

Teknoloji: Python 3.13, MediaPipe Pose Landmarker (full), OpenCV, Streamlit 1.68, pytest. Git deposu, Windows.

## 2. Depo yapısı

| Yol | İçerik |
|---|---|
| `src/` | Hesaplama modülleri: `reba.py` (REBA tabloları ve puanlama), `analysis.py` (açı serileri, kalibrasyon, riskli kare seçimi, kol sarkıyor önerisi), `standard_time.py`, `angles.py`, `pose_extract.py`, `degradation_test.py`, `reba_eval.py` vb. |
| `app/app.py` | Streamlit uygulaması (açılış + 4 adım + "Zor koşullar") |
| `app/landing.py` | Açılış sayfası (HTML/CSS), `app/assets/` hazır görseller ve JSON'lar |
| `scripts/` | Karşılaştırma deneyi araçları, ekran görüntüsü, senaryo tablosu, REBA uyumu, açılış görsellerini üreten betik |
| `tests/` | 102 test (`python -m pytest`) |
| `outputs/final/` | Final sonuçları, grafikler, ekran görüntüleri (`figures/ui/`), `sonuclar.md`, senaryo tablosu |
| `DECISIONS.md` | Belirsiz kararlar ve "doğrulanmalı" maddeleri |
| `README.md` | Kurulum, çalıştırma, demo adımları |
| `rapor/` | Ön rapor |

`videos/`, `models/*.task`, `outputs/` (özet ve `outputs/final/` hariç) ve `app_cache/` depoya girmez. `outputs/final/uygulama/` (Sonucu kaydet dışa aktarımları) `.gitignore`'dadır.

## 3. Uygulama (sade arayüz)

Adres parametresiyle doğrudan açılabilir: `?adim=giris|video|durus|risk|sure|zor&video=squat.mp4&kare=968`.

- **Açılış:** büyük başlık ve "Başla"; stoop'un en riskli anından örnek çıktı (şematik çizim üzerinde "Bel eğimi 106° · REBA 6 — Orta", senaryo: 5–10 kg koli, sık tekrar; yük ve tekrar kullanıcı girdisidir); "Gözle değil, ölçerek" karşılaştırması; kanıt şeridi; "Nasıl çalışır?" (4 adım); "Nerede işe yarar?" (4 şematik çizim); "Dürüst not".
- **1 Video seç → 2 Duruşa bak → 3 Risk puanı → 4 İş süresi**, ayrıca **Zor koşullar** (sis, yağmur, karanlık, bulanıklık, gürültü, engel kaydırıcıları; "doğru görüyor / göremiyor / sessiz hata").
- Her ekranda tek cümlelik "Bu ekranda: …" açıklaması. Teknik terim yok ("kalibre", "ofset", "bant", "visibility" yasak, testle denetlenir). Tek renk sistemi: **madde puanı** yeşil=1, sarı=2, turuncu=3, kırmızı=4; risk kelimeleri (Düşük/Orta/Yüksek/Çok yüksek) yalnızca toplam REBA kartında.
- Kartlarda madde puanı etiketi ("puan X/4"; bel: Dik / Hafif eğik / Eğik / Çok eğik; kol: Gövdeye yakın / Hafif açık / Açık / Çok açık).
- **Kalibrasyon varsayılanı** "en sakin dik bölüm" (1 s pencere, |ortalama| < 15°, sd < 2°): squat −6,35°, standing −6,05°, stoop −5,59° (ön rapor: −6,12°). Eskiden varsayılan "ilk 3 s" idi ve dik duran karede bel −19° gösteriyordu.
- **Kol sarkıyor (−1) önerisi:** gövde > 60°, dirsek omzun altında ve kola yakın dikey ise program öneri olarak işaretler; kullanıcı kaldırabilir. 49 doğrulama karesinde 7 karede verir (hepsi stoop).
- Yüzler bulanıklaştırılır. Sayfada hiçbir yerde kişi fotoğrafı yoktur: hero ve adım 1 çizimdir, diğer adım kesitleri video karesi içermeyen arayüz parçalarıdır.

## 4. Sayısal sonuçlar (kaynak: `outputs/final/sonuclar.md`)

- **REBA tabloları:** Tablo A 60/60, Tablo B 36/36 (ergo-plus çalışma sayfası; ÜK1–AK1–Bilek3 hücresi 18.12.2026'da 3'ten 2'ye düzeltildi, Cornell slaytında 3 yazıyor), Tablo C 132/144 hücre kaynakla aynı. Elle hesaplanmış 9 örnek duruşun hepsi program çıktısıyla aynı.
- **49 doğrulama karesinde program/elle uyumu (kalibreli):** gövde 49/49, üst kol 41/49, alt kol 49/49, toplam REBA 44/49 (%90), 49/49 ±1 içinde. Kalibrasyonsuz gövde yalnızca 29/49. Gövdede %100 uyumun büyük kısmı ±5° "dik" varsayımına bağlı.
- **Kol −1 önerisiyle:** program ve elle aynı düzeltmeyi uygularsa toplam 44/49; yalnızca program uygularsa üst kol 34/49, toplam 39/49 (bu yüzden karşılaştırma deneyinde değerlendiriciye bu düzeltme ayrıca sorulmalı).
- **Gövde açısında ortalama mutlak fark:** 5,0° (49 kare).
- **Çömelme–belden eğilme farkı:** 51,6° (stoop maksimum 100,3°, squat 48,6°; rapordaki yuvarlanmış değerler çıkarılırsa 51,7 çıkar, bu yalnızca yuvarlama farkı).
- **Standart zaman:** çevrim önerisi squat 4/4, stoop 6/6. Çevrim tanımı 18.12.2026'da düzeltildi: çevrim = bir tekrarın başlangıcından sonrakinin başlangıcına; eğik geçen süre ayrı değer. Son tekrar eksik çevrim sayılır ve ortalamaya/standart süreye girmez. Ortalama çevrim süresi squat 6,79 s (3 tam çevrim; eski tanımla 2,87 s), stoop 6,89 s (5 tam çevrim; eski 2,39 s).
- **Dayanıklılık:** 6 bozulma türü (Gaussian blur, gürültü, karartma, sis, siyah blok, yağmur) denendi (yalnızca squat.mp4'ün ilk 14 s'si, tek kişi). Sessiz hata örneği: squat kare 168, şiddetli yağmur; gövde 42,0° → 22,2°, güven 0,99, yani program yüksek güvenle yanlış ölçüyor.
- **Senaryo tablosu** (`outputs/final/senaryo_squat_stoop.md/.csv`): squat ve stoop en riskli aday için üç girdi setinde REBA. Stoop kare 204, set (b), kol önerisi açık: **REBA 6 — Orta**; set (a, yük yok) aynı karede REBA 3 — Düşük.

## 5. Testler ve git

- `python -m pytest`: **107 test geçiyor** (son çalıştırma 18.12.2026). Kapsam: REBA tabloları ve puanlama, standart zaman, kalibrasyon, kol sarkıyor, karşılaştırma araçları, uygulama duman testleri (tüm adımlar, jargon yok, açılış sayfası, hero değerlerinin uygulama hesabıyla aynı olması), açılış varlıklarının kaynaklarla tutarlılığı. `videos/` ya da `outputs/` yoksa ilgili testler atlanır.
- Son commitler: açılış sayfası yeniden tasarımı (90ceb14), hero senaryo (b) (17d1e20), kişi fotoğrafının kaldırılması (e4ca8f3), video karelerinin kesitlerden çıkarılması (811de87), adım 1 çizimi (0b247ef), eski kesit silindi (e85b52b).
- Çalıştırma: `.venv\Scripts\streamlit run app/app.py` → `http://localhost:8501`.

## 6. Bilinen sınırlar (sunumda dürüstçe söylenecek)

- Doğrulama **tek kişide ve tek çekim ortamında** (49 kare). Kalibrasyonun ikinci kişide denenmesi (14 kare) final analize alınmadı.
- **Diz ve bilek tek kameradan güvenilir ölçülemiyor**; ayak bileği güveni düşükse diz önerilmez, kullanıcı girer. Boyun ve bilek ölçülmüyor.
- Program bazen **emin görünürken yanılıyor** (sessiz hata); kritik anlarda karar kullanıcıda. Uzman değerlendirmesinin yerini almaz, ön tarama aracıdır.
- Gövde "dik" payı ±5° rapordaki varsayımdır, REBA'da tanımlı değildir.
- Hero örneğindeki "Bel eğimi 106° · REBA 6" bel puanı 4/4 iken toplamın orta çıkması, yük ve tekrar kullanıcı girdisi olduğu içindir; yük girilmezse aynı karede REBA 3 çıkar.

## 7. Açık işler

1. **Karşılaştırma deneyi sonuçsuz:** `outputs/final/karsilastirma/reba_formu.csv` kör doldurulmalı (kareler hazır: squat 4, stoop 4; iskeletsiz, yüzler bulanık); sonra `scripts/compare_reba.py` çalıştırılacak. Gerçek uyum ve süre karşılaştırması bu yüzden henüz yok.
2. **Doğrulanmalı (DECISIONS.md):** Tablo C'nin Puan B = 12 sütunu (kaynaktan okunamadı, yaygın değerler yazıldı). `reba_ornekler.csv` içindeki 9 örnek bir çevrim içi REBA hesaplayıcısıyla kontrol edilmeli.
3. Sunumdan önce uygulamayı açıp demo adımlarını (README "Demo adımları") bir kez gözle denemek.

## 8. Çalışma kuralları (proje boyunca geçerli)

- Ön test dosyaları ve `outputs/` altındaki mevcut sonuçlar değiştirilmez; yeni dosya eklenir.
- Hiçbir sayı uydurulmaz; çalıştırılmamış sonuç yazılmaz.
- Hesaplama modüllerine (`src/`) arayüz çalışmalarında dokunulmaz.
- Her aşama sonunda test çalıştırılır ve ayrı commit atılır.
