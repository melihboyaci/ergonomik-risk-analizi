# Kararlar (final aşaması)

Belirsiz durumlarda seçilen yol ve gerekçesi. **"Doğrulanmalı"** etiketli maddeler ekip tarafından kontrol edilmeli.

## Doğrulanmalı

1. **Tablo B, üst kol 1 – alt kol 1 – bilek 3 hücresi: 18.12.2026'da 3'ten 2'ye DÜZELTİLDİ** (ayrıntı: aşağıdaki "Tablo B düzeltmesi"). Kalan tek şey, değerin Hignett & McAtamney (2000) orijinal makalesinden de görülmesidir (makaleye erişilemedi).
2. **Tablo C, Puan B = 12 sütunu** (Puan A = 1..12 için 7, 8, 8, 9, 9, 10, 11, 11, 12, 12, 12, 12). Bu sütun kaynak PDF'ten metin olarak okunamadı; yaygın kullanılan değerler yazıldı. Diğer 132 hücre kaynakla birebir aynı. Testler bu sütunu kullanmıyor.
3. **Çevrim içi hesaplayıcı karşılaştırması:** `outputs/final/reba_ornekler.csv` içindeki 9 örnek, bir REBA hesaplayıcısıyla tek tek girilip toplam puanlar karşılaştırılmalı.

## Aşama 1 – REBA modülü

- **Kaynak doğrulaması:** Madde kuralları ve Tablo A/B/C, Cornell slaytlarından (ergo.human.cornell.edu/Pub/AHquest/Cornell_REBA.pdf) metin olarak çıkarılıp karşılaştırıldı. Tablo A 60/60, Tablo B 35/36, Tablo C 132/144 hücre kaynakla aynı (kalanlar yukarıda).
- **Sınır değerleri:** Bant sınırı olan değer alttaki banda yazıldı (gövde 20° → 2, 60° → 3; üst kol 20° → 1, 45° → 2, 90° → 3; alt kol 60° ve 100° → 1; diz 30° ve 60° → +1). REBA metni "0–20°", "20–60°" dediği için sınırın hangi tarafa düştüğü kaynakta açık değil; bu yorum tutarlı biçimde uygulandı.
- **Gövde "dik" payı ±5°** (rapordaki varsayım, REBA'da tanımlı değil). Geriye eğilme 5–20° → 2, >20° → 3.
- **Üst kol düzeltmeleri** sonrası puan 1–6 aralığına kırpılır (destekli kol en az 1).
- **Diz ek puanı:** Ayak bileği güveni < 0,5 ise ya da kare doldurulmuşsa öneri yok (`None`). Kullanıcı onaylamadan toplam puan hesaplanmaz (hata verir); arayüz bu durumda kullanıcıdan değer ister.
- **Sınıra yakın bayrağı:** kalibre gövde 20°/60°'ye, üst kol 20°/45°/90°'ye 5°'den yakınsa. Gövde ±5° dik sınırı ve üst kol −20° sınırı bayrağa dahil edilmedi (istenen sınırlar dışında).
- **Uyum analizinde (reba_uyum.csv) ölçülmeyen maddeler sabit:** boyun 1, bacak 1 (diz ek puanı 0), bilek 1, yük 0, kavrama 0, aktivite 0. Böylece toplamdaki fark yalnızca gövde, üst kol ve alt kol açılarından gelir. Diz bu analize alınmadı (istenen üç madde).
- **Kalibrasyon ofseti** rapordaki gibi standing videosunun yumuşatılmış gövde açısı ortalamasından hesaplanır (−6,12°); yalnızca gövdeye uygulanır.

## Aşama 2 – Standart zaman

- **Çevrim tanımı (18.12.2026'da DÜZELTİLDİ, aşağıdaki "Çevrim tanımı düzeltmesi" bölümüne bakın; bu madde eski tanımı anlatır, tespit eşiği hâlâ geçerli):** gövdenin eşiğin üstünde kaldığı hareket bölümü (eğilme başlangıcından dik konuma dönüşe). Eşik = taban + 0,25 × (tepe − taban), taban = eğrinin 10. yüzdeliği. Tekrarlar arasındaki dik bekleme çevrime dahil değil. Gerekçe: her çevrim aynı şekilde tanımlanır; ilk ve son çevrim diğerleriyle karşılaştırılabilir. Bekleme dahil edilmek istenirse arayüzde sınırlar elle düzeltilebilir.
- **Tepe parametreleri:** belirginlik 15°, tepeler arası en az 1 s, tepe en az 20°. Squat ve stoop'ta belirginlik 10–30° aralığında çevrim sayısı değişmiyor (test edildi).
- **Bant oranları** REBA gövde ve üst kol puan bantlarıyla (Aşama 1'deki aynı fonksiyonlar) hesaplanır; gövde kalibre açıdan.
- **R ve a** yalnızca kullanıcı girdisi; varsayılan R = 100, a = 0.

## Aşama 3 – Streamlit uygulaması

- **Sekmeler kenar çubuğunda** (radyo düğmesi). İstenen dört sekme aynı; adres çubuğundan `?sekme=analiz|reba|zaman|dayaniklilik` ile doğrudan açılabildiği için sunum ekran görüntüleri otomatik alınabiliyor.
- **Poz önbelleği:** Video ön testte işlendiyse `outputs/<ad>_landmarks.csv` salt okunur kullanılır (aynı dosya adı ve kare sayısı); değilse çıkarım bir kez yapılıp `app_cache/` altına yazılır (dosya adı + boyut + ilk 1 MB özetine göre).
- **Kalibrasyon varsayılanı "ilk 3 s"** (istendiği gibi). ⚠ squat ve stoop klipleri hareketin ortasında başlıyor; ilk 3 s ortalaması 12° ve 19° çıkıyor. Uygulama aralık dik duruş gibi görünmüyorsa (std > 3° veya |ort| > 15°) uyarı veriyor. Ek seçenekler: elle aralık, "en sakin dik bölüm (otomatik)" (squat −6,4°, stoop −5,7°) ve "ayrı dik duruş videosu" (standing.mp4: −6,12°, rapordaki yöntem). **Demo için "Ayrı dik duruş videosu" önerilir.**
- **Riskli kare seçimi:** her kare varsayılan kullanıcı girdileriyle (boyun 1, bilek 1, yük 0, kavrama 0, aktivite 0) puanlanır; sıralamada diz ek puanı tüm karelerde 0 alınır (diz güvenilmez; aksi hâlde dizi ölçülemeyen kareler geri plana düşüyordu). Eşitlikte gövde açısı büyük olan önce; kareler arası en az 1,5 s (ayarlanabilir), varsayılan 4 kare (3–5).
- **Kullanıcı maddeleri kare başına**, görev maddeleri (yük, şok, kavrama, aktivite, tek ayak) tüm kareler için ortak girilir.
- **Süre ölçümü** "Değerlendirmeye başla" ile başlar, "Değerlendirmeyi bitir ve kaydet" ile biter ve özet JSON'a yazılır.
- **Dayanıklılık sekmesi** tek kareyi IMAGE modunda işler (videodaki VIDEO modu kareler arası takip kullanır; tek karede kullanılamaz). Bu yüzden temiz karedeki açı videodaki yumuşatılmış açıdan birkaç derece farklı olabilir. Bozulma parametreleri ön testteki albumentations dönüşümleriyle aynı; sis için saydamlık yoğunluğa bağlı (0,08 + 0,2 × yoğunluk, en çok 0,4).
- **Dışa aktarım:** `outputs/final/uygulama/<video>_<zaman>_{reba,cevrimler,bantlar}.csv` ve `_ozet.json`.
- **Yüz bulanıklaştırma** varsayılan açık (yüz noktaları 0–10'u kapsayan kare bölge).

## Aşama 4 – Karşılaştırma deneyi araçları

- **Kare seçimi uygulamayla aynı fonksiyonla** (`analysis.risky_frames`) yapılır. Varsayılan kalibrasyon "standing" (ayrı dik duruş videosu); uygulamada da aynı yöntem seçilmeli ki iki taraf aynı kareleri değerlendirsin. Seçim `secim.json`'a yazılır (puan içermez).
- **Kör değerlendirme:** PNG'ler iskeletsiz, yüzler bulanık; form yalnızca video, kare, zaman ve boş madde sütunları içerir. Mevcut form varsa üzerine yazılmaz, zaman damgalı yeni form oluşturulur.
- **Elle süre** formdaki ilk başlangıç ile son bitiş saati arasından; **program süresi** uygulamanın `_ozet.json` dosyasındaki `degerlendirme_suresi_s` değerinden alınır.
- **Program sonucu**, uygulamanın REBA sekmesinden kaydedilen `_reba.csv` dosyasıdır (kullanıcının girdiği boyun, bilek, yük vb. dahil). Eşleştirme video adı + kare numarasıyla yapılır.
- Gerçek karşılaştırma verisi henüz yok; `compare_reba.py` yalnızca yapay test verisiyle (tests/test_comparison.py, geçici klasörde) denendi.

## Aşama 5 – Sunum malzemesi

- **Ekran görüntüleri** `scripts/app_screenshots.py` ile alınır: Edge başsız açılır, Chrome DevTools Protocol ile (Streamlit'le gelen `websockets` paketi) her sekmeye gidilir. Edge'in basit `--screenshot` modu Streamlit'in yüklenmesini beklemediği için kullanılmadı.
- Ekran görüntülerinde kalibrasyon "ayrı dik duruş videosu"; REBA ekranı squat ile alındı (stoop'ta diz girişi beklendiği için kareler puansız görünür).
- **Sessiz hata görseli** squat'ın riskli karelerinden en büyük sapmayı veren kare ile şiddetli yağmurda (seed 42) üretildi; tek kare, IMAGE modu.
- **sonuclar.md**'deki tüm sayılar `reba_uyum.csv`, `cevrimler.csv`, `bant_sureleri.csv`, `sessiz_hata.json` ve test çıktılarından alındı.

## Arayüz yeniden tasarımı (17.12.2026)

Hedef: konuyu bilmeyen bir dinleyici her ekranı 10 saniyede anlayabilsin. Hesaplama modülleri (`reba.py`, `standard_time.py`, `analysis.py`'nin kalibrasyon dışındaki kısmı) değişmedi. Bu bölüm Aşama 3'teki arayüz kararlarının yerine geçer.

- **Kalibrasyon hatası ve yeni varsayılan.** Eski varsayılan (ilk 3 s) squat.mp4'te kişi çömelmeye başlarken ölçüyordu: ortalama +12,0°, dik duran karelerde bel −19° görünüyordu. Yeni varsayılan "en sakin dik bölüm" (`analysis.calibration_auto`):
  - 1 s'lik kayan pencereler arasında |ortalama| < 15° ve standart sapma < 2° olanlar aday olur.
  - Adaylar içinden standart sapması en küçük pencere seçilir.
  - Aday yoksa kalibrasyon kapalı kalır ve ekranda tek cümle görünür: "Videoda kişinin dik durduğu sakin bir an bulunamadı; açılar düzeltilmeden gösteriliyor."
  - Bulunan değerler: standing −6,05°, squat −6,35°, stoop −5,59°. Ön rapor değeri (standing ortalaması) −6,12°; üçü de 1,5° içinde (`tests/test_calibration.py`).
- **|açı|'ya ek ağırlık verilmedi.** İlk denemede puan = sd + 0,1·|ortalama| idi ve squat'ta −1,59° bulundu: 0'a yakın pencereyi ödüllendirmek, kişinin 5,4–6,4 s'de başı önde, omuzları düşük durduğu anı seçtirdi. Kişinin kamerada görünen dik duruşu 0° değildir (ofset bunun için var), bu yüzden yalnızca sakinlik ölçüt alındı.
- **"Hareketsiz dik kare" testi.** Hareketsiz dik kare = önerilen tekrarların ±0,5 s dışı ve ±0,5 s çevresinde sd < 1° olan kareler.
  - standing: tüm hareketsiz dik kareler |açı| < 5° (en büyük 1,9°).
  - squat: 410 karenin 8'i (5,78–5,90 s) 5,0–5,3°. Kişi o an başı önde, omuzları hafif düşmüş duruyor (kare 351'e bakıldı). Bu gerçek bir duruş farkı, kalibrasyon hatası değil.
  - Bu yüzden testte ölçüt: kareler en az %97 oranında |açı| < 5°, hepsi < 6°, ortanca < 1,5°.
- **Renk sistemi = REBA madde puanı.**
  - Renkler: yeşil 1, sarı 2, turuncu 3, kırmızı 4.
  - Bel: |a| ≤ 5° yeşil; 5–20° sarı; 20–60° turuncu; > 60° kırmızı.
  - Kol yüksekliği: ≤ 20° yeşil; 20–45° sarı; 45–90° turuncu; > 90° kırmızı.
  - Diz eki: 0 yeşil, +1 sarı, +2 turuncu.
  - REBA toplamı: 1–3 yeşil, 4–7 sarı, 8–10 turuncu, 11–15 kırmızı. "İhmal edilebilir" de yeşil ("düşük" içinde).
  - ⚠ İstekteki örnekte "Bel eğimi 32° — Orta" yazıyordu. Bu sistemde 32° turuncu görünür, çünkü REBA bel puanı 3/4'tür. Böylece renkler raporun Tablo 3.3 sınırlarıyla (±5°, 20°, 60°) birebir aynı kalır ve dört renk de kullanılır. Kart etiketleri aşağıdaki "Madde puanı etiketleri" bölümünde değişti.
- **"Duruşa bak" ekranında 3 kart:** Bel eğimi, Kol yüksekliği, Diz.
  - Diz güvenilmezse kart "Bu karede diz ölçülemedi" der.
  - Dirsek, "en fazla 3 kart" ve "en fazla 5 sayı" sınırı için "Ayrıntılı grafik" bölümüne alındı.
  - Kaydırıcının sayı etiketi gizlendi; konum zaman şeridindeki işaretle görünür.
- **Kol yüksekliği gövdeye göredir.** Bu yüzden açıklamalar "omuzun üstünde" yerine "gövdeden çok açık" gibi yazıldı: stoop'ta kişi eğilince kol yere sarkar ama gövdeyle açısı 104°'dir.
- **Risk puanı ekranı:**
  - En fazla 3 aday (varsayılan 3, Gelişmiş'te 3–5). En riskli aday ilk sırada.
  - Görev soruları (yük, tutuş, tekrar) adaylar arasında ortaktır. Kare soruları (diz, boyun, bilek, diğer) her adayın kendine aittir.
  - Yük seçenekleri REBA'ya şöyle aktarılır: "5 kg altı" → 0 kg, "5–10 kg" → 5 kg, "10 kg üstü" → 11 kg. Hepsi aynı yük puanını verir (0/1/2); dışa aktarılan `girdi_load_kg` bu temsilî değerdir.
  - "Tutuş" iyi/orta/kötü → kavrama 0/1/2 ("kabul edilemez" = 3, bu ekranda yok).
  - "Hareket sık tekrarlanıyor mu?" → aktivite +1 (dakikada > 4 tekrar). Diğer iki aktivite maddesi "Diğer sorular" bölümündedir.
- **Değerlendirme süresi** artık düğmeyle başlamıyor: risk ekranı ilk açıldığında başlar, "Sonucu kaydet" ile yazılır.
  - Karşılaştırma deneyinde Gelişmiş'ten kalibrasyon "Ayrı dik duruş videosu" ve aday sayısı 4 seçilmeli (`export_comparison_frames.py` varsayılanlarıyla aynı kareler).
  - `_reba.csv` sütunları eskisiyle aynı; `compare_reba.py` değişmedi.
- **Zor koşullar:**
  - Her kaydırıcıda dört kademe vardır (Yok/Az/Orta/Çok), sayı yoktur. Kademeler ön testteki bozulmalara eşlendi: sis 0/0,3/0,6/0,9; yağmur yok/drizzle/heavy/torrential; karanlık γ 1/2/3/4,5; bulanıklık σ 0/3/6/10; gürültü 0/0,1/0,2/0,35; engel 0/2/4/8 blok.
  - Sonuç üç durumdan biridir:
    - Gri "kişiyi göremiyor": kişi bulunamadı ya da eminlik < 0,5. Eminlik 0,8'in altında ve sapma > 10° olduğunda da gri gösterilir.
    - Kırmızı "sessiz hata": eminlik ≥ 0,8 ve sapma > 10°.
    - Yeşil "hâlâ doğru görüyor": sapma ≤ 10°.
- **Görünüm:**
  - `.streamlit/config.toml` ile açık tema, temel yazı boyu 18 px ve `toolbarMode = "minimal"` (Streamlit menüsü ve Deploy düğmesi gizli).
  - Geniş düzen; kenar çubuğu kapalı başlar, Gelişmiş bölümü orada kapalı durur.
  - Sayfa geçişinde yanıtların kaybolmaması için "w_" ile başlayan durum anahtarları her çalıştırmada korunur.

## Madde puanı etiketleri ve kol sarkma düzeltmesi (17.12.2026)

- **Kartlar risk değil madde puanı söyler.** Bel, kol ve diz kartlarındaki renk ve etiket REBA madde puanıdır; "Düşük/Orta/Yüksek/Çok yüksek" yalnızca toplam REBA sonuç kartında geçer. Gerekçe: tek bir maddenin puanı (örneğin bel 3/4) tek başına bir risk düzeyi değildir; kişiyi riskli yapan bütün maddelerin birleşimidir.
  - Bel: Dik (puan 1) / Hafif eğik (2) / Eğik (3) / Çok eğik (4).
  - Kol: Gövdeye yakın / Hafif açık / Açık / Çok açık (1–4).
  - Diz: Düz / Biraz bükülü / Çok bükülü (bacak puanı 1–3).
  - Her kartta "puan X/4" yazar. Renk değişmedi: 1 yeşil, 2 sarı, 3 turuncu, 4 kırmızı.
  - Lejant iki ayrı ölçek gösterir: "Madde puanı: puan 1–4" (tüm ekranlarda) ve "REBA toplamı: 1–3 Düşük, 4–7 Orta, 8–10 Yüksek, 11–15 Çok yüksek" (yalnızca risk ekranında).
- **Üst kol −1 önerisi (öne eğilmiş, kol yerçekimiyle sarkıyor).** REBA, kol yerçekimi yönünde sarkıyor ya da bir yere dayalıysa üst kol puanından 1 düşer. Program bunu kendisi önerir (`analysis.arm_hanging`), kullanıcı işareti kaldırabilir.
  - Koşul: kalibre bel > 60° VE dirsek omzun altında VE omuz→dirsek doğrultusu düşeyden < 20° sapıyor (görüntü düzleminde). Omuz ya da dirsek güveni < 0,5 ise öneri yok.
  - Eşikler veriye bakarak seçildi: stoop'ta bel > 60° olan 560 karede omuz→dirsek düşeyden %5–%95 aralığında 1,7°–12,1° sapıyor (ortanca 7,5°). Squat'ta kollar öne uzatıldığı için 87–94° sapıyor; öneri çıkmıyor.
  - Gelişmiş/“Diğer sorular”daki "Kol bir yere dayalı" kutusuyla aynı REBA maddesine (arm_supported) gider; ikisinden biri işaretliyse −1 uygulanır, iki kez düşülmez.
  - Dışa aktarılan `_reba.csv`'ye `kol_sarkiyor_onerisi` sütunu eklendi.
  - **Stoop zirvesi (kare 204, bel 105,8°, üst kol 103,6°, diğer girdiler varsayılan):**

    | Diz yanıtı | Üst kol önce → sonra | REBA önce → sonra |
    |---|---|---|
    | Çok bükülü (+2) | 4 → 3 | 8 (Yüksek) → 7 (Orta) |
    | Biraz bükülü (+1) | 4 → 3 | 6 → 5 (ikisi de Orta) |
    | Düz (0) | 4 → 3 | 4 (Orta) → 3 (Düşük) |

    Aynı öneri stoop'un diğer adaylarında da (kare 968, 1880, 2286) çıkıyor ve hepsinde üst kol 4 → 3 oluyor (`tests/test_arm_hang.py`).
  - sonuclar.md'deki 49 karelik uyum tablosu bu öneriyle yeniden hesaplandı (`scripts/reba_uyum_kol.py` → `reba_uyum_kol*.csv`; eski `reba_uyum*.csv` dosyaları olduğu gibi duruyor). Öneri çıkan karelerde −1 hem elle hem program puanına uygulandı: kol sarkması açı ölçümü değil görüntüden verilen bir karardır, değerlendirici de aynı görüntüyü görür. Yalnızca programın uyguladığı senaryo da tabloda ayrıca verildi.
  - Karşılaştırma deneyinde değerlendirici öneriyi kendi görüşüne göre bırakır ya da kaldırır; formda bu düzeltme ayrıca sorulmalı.

## Açılış sayfası (17.12.2026, 18.12.2026'da yeniden tasarlandı)

İlk sürüm (tek ekran, yalnızca metin) yerini aşağıdaki tasarıma bıraktı. Sayfa `app/landing.py` içindedir (HTML/CSS, `st.markdown`); `app/app.py` yalnızca `landing.render()` çağırır. Hesaplama modülleri (`src/`) değişmedi.

- Yönlendirme aynı: adres parametresi olmadan ya da `?adim=giris` açılış sayfasını açar; "Başla" adım 1'e götürür; `?adim=...` ile gelen adresler doğrudan ilgili adımı açar.
- `frontend-design` becerisi bu ortamda yoktu ("Unknown skill"); tasarım kararları elle verildi: tek vurgu rengi (mavi), büyük başlık ölçeği, ince gölgeli kartlar, ortak ızgara; 700 px altında tek sütuna iner (390 px genişlikte yatay taşma yok, denendi).
- **Hero görseli** stoop.mp4'ün uygulamanın seçtiği ilk (en riskli) adayıdır: kare 204 (3,4 s). Uygulamadaki `candidates()` ile aynı sıralama kullanıldı. Yüz `analysis.blur_faces` ile bulanıklaştırıldı; baş öne eğikken gözlük/kulak açıkta kaldığı için betikte ek bir geniş bulanıklık daha uygulanır (`src/` değişmedi). Etiketteki değerler elle yazılmadı: `scripts/landing_assets.py` uygulamanın hesabından üretip `app/assets/hero_stoop.json` dosyasına yazar; `tests/test_app.py` aynı değerleri uygulamayı çalıştırarak karşılaştırır.
- **Hero senaryosu (18.12.2026, ikinci karar):** İlk denemede varsayılan girdilerle (yük yok, tekrar yok) bu karede bel eğimi 106° (bel puanı 4/4, kırmızı) iken REBA 3 — Düşük çıkıyordu; bu, kırmızı bir eğilmenin yanında şaşırtıcı görünüyordu. Etiket artık `scripts/scenario_table.py` senaryo (b) girdileriyle üretilir: yük 5–10 kg (uygulamada 5 kg), tutuş orta, sık tekrar (>4/dk, aktivite +1), dizler düz (stoop'un gerçek duruşu), kol "sarkıyor (−1)" programın önerdiği gibi. Sonuç: bel eğimi 106°, REBA 6 — Orta (`outputs/final/senaryo_squat_stoop.csv` stoop kare 204, set b, kol önerisi açık satırıyla aynı). Etiketin altında küçük yazıyla "Senaryo: 5–10 kg koli, sık tekrar. Yük ve tekrar kullanıcı girdisidir." yazar; yük ve tekrar videodan ölçülmez, kullanıcının girdisidir ve bu açıkça belirtilir. Değerler yine uygulamanın hesabından alınır (`hero_stoop.json`); `tests/test_app.py` uygulamayı bu girdilerle çalıştırıp aynı sonucu doğrular.
- **Hero görseli fotoğraf değil, çizimdir (18.12.2026):** Ekip üyesinin fotoğrafı ana sayfadan kaldırıldı (`hero_stoop.jpg` silindi). Gerçekçi fotoğraf üretecek araç olmadığından yerine "Nerede işe yarar" kartlarındaki tarzda büyük şematik çizim (yerden yük kaldırma) kondu. Etiket "Örnek çıktı" başlığı taşır ve "Çizim şematiktir" der; değerler (106°, REBA 6 — Orta) stoop.mp4 kare 204'ten uygulamanın hesabıyla üretilir (`hero_stoop.json`). "Nasıl çalışır" kesitleri uygulamanın kendi ekran görüntülerinden alınır, ama video karesi içeren bölgeler kırpmanın dışında bırakıldı (kartlar, renkli şerit, sorular, REBA kartı, tekrar şeridi ve düğmeler kalır); sayfada hiçbir yerde kişi görüntüsü yoktur.
- **`outputs/final/uygulama/`:** uygulamadaki "Sonucu kaydet" düğmesinin yazdığı dışa aktarımlar (squat_pexels için bir demo denemesi, 2 çevrim; 17.12.2026 23:37). Demo için gerekli değildir, uygulama düğmeye basılınca yeniden oluşturur; `.gitignore`'a eklendi, depoya girmez.
- **Kanıt şeridi** sayıları `app/assets/kanit.json` içinden gelir; betik bunları `outputs/` dosyalarından hesaplar, `tests/test_landing_assets.py` yeniden hesaplayıp eşitliği denetler:
  - 5,0° = 49 doğrulama karesinde gövde açısında sistem–elle ölçüm ortalama mutlak farkı (ön rapor Bölüm 4.2, `outputs/summary.md`).
  - 51,6° = stoop ile squat'ın en büyük gövde eğimi farkı: 100,2565 − 48,6366 = 51,62 (`outputs/*_angle_stats.json`; ön rapor Bölüm 4.1). Raporun Özet bölümündeki yuvarlanmış değerler (48,6 ve 100,3) çıkarılırsa 51,7 çıkar; bu yalnızca yuvarlama farkıdır, sayfa raporun "51,6°" değerini kullanır.
  - 6 = bozulma testinde "Temiz" dışındaki bozulma türü sayısı (Gaussian blur, Gaussian gürültü, karartma, sis, siyah blok, yağmur; ön rapor Bölüm 3.7 ve 4.5). Test yalnızca squat.mp4'ün ilk 14 saniyesinde, tek kişide yapıldı.
  Üç sayının üçü de ön rapordaki değerlerle uyuşuyor; uyuşmazlık yok.
- **Nasıl çalışır** görselleri uygulamanın kendi ekran görüntülerinden (`outputs/final/figures/ui/`) kırpılır (`app/assets/adim_1..4.jpg`); emoji ya da simge kullanılmadı.
- **Nerede işe yarar** çizimleri elle yazılmış koordinatlı SVG çöp adamlardır (uygulamanın iskelet renkleriyle; gövde ya da kol, madde puanı renginde). Ölçüm değildir; sayfada "Çizimler şematiktir; ölçüm değildir" yazar. Kart metinleri tek cümledir ve sayı içermez.
- **Dürüst not** mevcut metnin kısaltılmışıdır; ön rapordaki sınırlardan "sonuçlar tek kişide ve tek çekim ortamında ölçüldü" cümlesi eklendi.
- Sayfada geçen sayılar yalnızca bilinen kaynaklardan gelir (hero etiketi, kanıt şeridi, rapor bölüm numaraları, adım rozetleri); `tests/test_app.py` bunun dışında sayı ya da yüzde olmadığını ve emoji olmadığını denetler. Teknik terim yasağı (kalibre, ofset, bant, visibility) açılış sayfası için de geçerlidir ve testlidir.
- `videos/` ve `outputs/` depoda olmadığı için sayfa yalnızca `app/assets/` altındaki hazır dosyaları okur; yeniden üretmek için `.venv\Scripts\python scripts\landing_assets.py`.

## Çevrim tanımı düzeltmesi (18.12.2026)

- **Kontrol sonucu:** Düzeltmeden önce `standard_time` çevrimi yalnızca gövdenin eşiğin üstünde kaldığı (eğik geçen) bölüm olarak ölçüyordu (`end_frame − start_frame`); tekrarlar arasındaki dik bekleme çevrime girmiyordu. Standart zaman iş etüdünde bir tekrarın tamamını (bekleme dahil) kapsamalıdır, bu yüzden tanım düzeltildi.
- **Yeni tanım:** çevrim süresi (GZ) = bir tekrarın başlangıcından bir sonrakinin başlangıcına (`cycle_end_frame`); son tekrar için başlangıcından bitişine. **Eğik geçen süre** ayrı bir değerdir (`egik_s`, eski tanımla aynı hesap) ve standart süreye girmez. Standart süre: NZ = GZ × R/100, SZ = NZ × (1 + a), GZ artık yeni çevrim süresidir. Çevrimin başlangıç/bitiş tespiti, eşik ve çevrim sayısı değişmedi (squat 4, stoop 6).
- **Arayüz (adım 4):** "Bir tekrarın ölçülen süresi X s → standart süre Y s" ve altında ayrı etiketle "Bunun içinde belin eğik geçen süresi Z s". Ayrıntı tablosunda "ölçülen (s)" ve "eğik geçen (s)" sütunları ayrıdır. "Sonucu kaydet" çıktılarına `egik_s` ve `egik_mean_s` eklendi.
- **Eksik son tekrar (18.12.2026, ekip kararı; önceki "doğrulanmalı" maddesi KAPANDI):** Son tekrarın ardından başka bir başlangıç olmadığı için o tekrar **eksik çevrim**dir. Süresi (GZ/NZ/SZ) boş (NaN) bırakılır ve **ortalamaya, standart sapmaya ve standart süreye girmez**; yalnızca tam çevrimler sayılır. N tekrar bulunur, M = N − 1 tam çevrim ortalamaya girer. Eğik geçen süre ortalaması da yalnızca tam çevrimlerden alınır. Hiç tam çevrim yoksa (tek tekrar) standart süre hesaplanmaz, ekranda uyarı verilir. Gerekçe: ilk düzeltmede son tekrar yalnızca kendi bitişine kadar ölçüldüğünden (squat 2,9 s, stoop 2,5 s; diğerleri 6,3–7,7 s) ortalama aşağı çekiliyor, sapma büyüyordu.
- **Arayüz (adım 4):** "Videoda N tekrar bulundu, M tam çevrim ortalamaya alındı." Zaman şeridinde son tekrar kesikli gri çerçevede ve "eksik çevrim" etiketiyle gösterilir (tam çevrimler numaralı mavi çerçeve). Ayrıntı tablosunda "durum" sütunu (tam çevrim / eksik çevrim); eksik tekrarın ölçülen ve standart süresi boş. Tekrarlar elle düzeltilirse son satır yine eksik sayılır.
- **Eski ve yeni ortalama süre** (`outputs/final/cevrim_tanimi_karsilastirma.md/.csv`, betik `scripts/cycle_definition_compare.py`; kalibrasyon standing, −6,12°). "Ara" sütunu, son tekrarın dahil edildiği ilk düzeltmenin değeridir ve yalnızca karşılaştırma içindir:

| Video | Tekrar / tam çevrim | Eski ortalama (eğik geçen) | Ara (son tekrar dahil) | Yeni ortalama (tam çevrimler) | Yeni sd |
|---|---|---|---|---|---|
| squat | 4 / 3 | 2,87 s | 5,82 s | **6,79 s** | 0,05 s |
| stoop | 6 / 5 | 2,39 s | 6,15 s | **6,89 s** | 0,70 s |

- `outputs/final/cevrimler.csv` (eksik tekrarın `gz_s/nz_s/sz_s` değerleri boş, `tam` sütunu eklendi) ve `figures/cevrim_tespiti.png` yeni kararla yeniden üretildi (`src/final_figures.py`); `bant_sureleri.csv`, `sessiz_hata.json` ve diğer grafikler aynı çıktı (değişmedi). Eski sütun anlamı: eskiden `gz_s` = eğik geçen süre; şimdi `egik_s`.

## Tablo B düzeltmesi (18.12.2026)

- **Hücre:** Tablo B, üst kol 1 – alt kol 1 – bilek 3. Kodda **3** vardı, **2** olarak düzeltildi (`src/reba.py`, `TABLE_B[0][0] = [1, 2, 2]`). Diğer 35 hücre değişmedi.
- **Kontrol nasıl yapıldı:** Orijinal makale (Hignett & McAtamney, 2000, Applied Ergonomics 31, 201–205) ücretli ve erişilemedi; **orijinal tablo doğrudan görülmedi**. Bunun yerine:
  - ergo-plus "REBA Employee Assessment Worksheet" PDF'indeki Tablo B görüntüsü yüksek çözünürlükte okundu: üst kol 1 satırı alt kol 1 için **1 2 2**, alt kol 2 için 1 2 3; diğer 5 satırın 35 hücresi kodumuzla aynı (kaynak: ergo-plus.com/wp-content/uploads/REBA.pdf).
  - Cornell slayt metni (Hedge, 2001 ve 2014 sürümleri) aynı hücre için 3 veriyor; ikisi de Hignett & McAtamney'i kaynak gösteriyor. Yani kaynaklar çelişiyor. Slayt, makaleden aktarılırken oluşmuş bir yazım farkı gibi duruyor, ama bu yorum doğrulanmadı.
  - İki bağımsız açık kaynak REBA gerçeklemesi (rs9000/ergonomics, yan941114/HFE-RULA-REBA) 2 kullanıyor; bir başka depo (daiyanoa1234-eng/reba-posture-check) "çoğu kaynakta 2" diye 2'yi seçmiş ve INSST NTP 601'in 2 verdiğini yazıyor (bu son iddiayı doğrulayamadım; INSST dosyası indirilemedi).
- **Karar:** 2 kullanıldı; birden çok kaynak 2 diyor ve kodlama çıktısı tek hücre farkıyla Cornell slaytından ayrılıyor. Sonuç Cornell slayt değerini isteyen biri için tek hücre farkıdır; orijinal makaleye erişen biri kontrol edebilir.
- **Etkisi (yeniden üretildi):** Bu hücre yalnızca **bilek puanı 3** olduğunda kullanılır (üst kol 1, alt kol 1). 49 karelik uyum analizinde bilek sabit 1 olduğu için `reba_uyum.csv`, `reba_uyum_kareler.csv`, `reba_uyum_kol*.csv` ve `reba_ornekler.csv` dosyaları `src/reba_eval.py` ve `scripts/reba_uyum_kol.py` ile yeniden üretildi ve **birebir aynı çıktı** (dosyalarda fark yok). Senaryo tablosu da (bilek girdisi yok) aynı. Etki yalnızca kullanıcı arayüzde bileği "Evet" ve ayrıca dönük/kırık işaretlerse, ve üst kol 1, alt kol 1 iken ortaya çıkar; o durumda posture B 3 yerine 2 olur.
- **Test:** `tests/test_reba.py::test_table_b_upper_arm_1_lower_arm_1_wrist_3_is_2` hücreyi ve tablonun bilekte azalmadığını sabitler (eski testler bu hücreyi kullanmıyordu).

- **Bant süreleri (18.12.2026):** "Sonucu kaydet" ile yazılan bant tablosu (`*_bantlar.csv`) videonun tamamını kapsar, yalnızca çevrim içi kareleri değil; eksik çevrim kararından etkilenmez. Hangi sürenin baz alındığı sütun başlığında yazılıdır: `sure_s (Videonun tamamı, X s)` ve `oran_yuzde (Videonun tamamı, X s)`; aynı bilgi özet JSON'da `bant_kapsami` alanındadır.
