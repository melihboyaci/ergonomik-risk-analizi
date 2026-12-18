# Yarı Otomatik REBA ve Standart Zaman Sistemi

**Bir telefon videosundan çalışanın duruş riskini ve işin standart süresini ölçen yarı otomatik araç.**
Pamukkale Üniversitesi, Bilgisayar Mühendisliği, Disiplinlerarası Mühendislik Projesi (2026).

![Açılış sayfası](outputs/final/figures/ui/0a_acilis_ilk_ekran.png)

## Ne işe yarar?

Ergonomi uzmanları bir çalışanın duruşunu genellikle gözle ve çalışma sayfasıyla değerlendirir. Açılar gözle tahmin edilir, her kare incelenemez, sonuç değerlendiren kişiye göre değişir. Bu araç:

1. Telefonla **yandan çekilmiş bir videodan** vücut noktalarını bulur ve **bel, kol ve diz açılarını ölçer.**
2. Ölçülen açılardan **REBA** (Rapid Entire Body Assessment, Hignett ve McAtamney 2000) puanını hesaplar. Ölçemediği maddeleri (yük, tutuş, boyun, bilek…) kullanıcıya tek tıklık sorularla sorar. Yani **yarı otomatiktir; son kararı kullanıcı verir.**
3. İşin kaç kez tekrarlandığını bulur ve **iş etüdü** yöntemiyle bir tekrarın **standart süresini** önerir.

Gövde açısını MediaPipe Pose (Google) bulur; risk puanlama ve süre hesabı bu projede yazılmıştır.

## Nasıl çalışır?

Uygulama dört adımdır; üstteki çubukla gezilir. Her ekranın başında o ekranın ne yaptığını anlatan tek bir cümle bulunur.

| Adım | Ne yapar |
|---|---|
| **1. Video seç** | Analiz edilecek video seçilir. Kişi tam yandan, baştan ayağa kadrajda olmalıdır. |
| **2. Duruşa bak** | Videonun üzerine iskelet çizilir; bel, kol ve diz açıları kartlarda görünür. Renk madde puanını gösterir: yeşil = 1, sarı = 2, turuncu = 3, kırmızı = 4. |
| **3. Risk puanı** | Program en riskli anı kendisi seçer. Birkaç soru yanıtlanınca **REBA puanı (1–15)** ve risk düzeyi çıkar. |
| **4. İş süresi** | Tekrarlar bulunur, çalışma hızı ve mola payı girilir, bir tekrarın standart süresi hesaplanır. |
| **Zor koşullar** | Sis, yağmur, karanlık gibi bozulmalarda programın kişiyi hâlâ doğru görüp görmediği denenir. |

### Duruşa bak

Kişi eğildikçe bel çizgisi yeşilden kırmızıya döner. Altta, videonun her anı için risk rengini gösteren bir zaman şeridi ve "belin ne kadar süre 20°'den fazla eğik olduğu" bilgisi vardır.

![Duruşa bak ekranı](outputs/final/figures/ui/2_durusa_bak.png)

### Risk puanı

Program, videoda belin en çok eğildiği anları aday olarak seçer. Kullanıcı yük, tutuş, tekrar gibi soruları yanıtlar; REBA puanı anında güncellenir. Program ölçemediği bir maddeyi (örneğin ayak bileği görünmüyorsa dizi) **tahmin etmez, kullanıcıya sorar.**

![Risk puanı ekranı](outputs/final/figures/ui/3b_risk_puani_stoop.png)

### İş süresi

Bel açısının zamanla değişiminden tekrarlar bulunur. Bir tekrarın süresi, başlangıcından sonrakinin başlangıcına kadar ölçülür. Ardından standart süre hesaplanır: **ölçülen süre × (çalışma hızı / 100) × (1 + mola payı)** (Kanawaty, 1992). Videonun sonunda başka bir tekrar başlamadığı için son tekrar **"eksik çevrim"** sayılır ve ortalamaya girmez.

![İş süresi ekranı](outputs/final/figures/ui/4_is_suresi.png)

Bulunan tekrarlar (örnek: squat 4, stoop 6 tekrar):

![Çevrim tespiti](outputs/final/figures/cevrim_tespiti.png)

### Zor koşullar

Görüntü bozulunca program kişiyi göremeyebilir. Daha tehlikeli olan durum, programın **yanılıp emin görünmesidir** ("sessiz hata"). Bu ekran, bunu kaydırıcılarla denemeyi sağlar.

![Zor koşullar ekranı](outputs/final/figures/ui/5_zor_kosullar.png)

## Ön test sonuçları

Aşağıdaki sayılar ön testte kullanılan özgün videolardan ve **49 elle değerlendirilmiş kareden** gelir (kaynak ve ayrıntı: [`outputs/final/sonuclar.md`](outputs/final/sonuclar.md)).

- **Gövde açısı:** elle ölçümle ortalama fark yaklaşık **5°**.
- **REBA madde uyumu** (program ile elle puan aynı çıkan kare, 49 kare):

  ![REBA uyumu](outputs/final/figures/reba_uyum.png)

  Dik duruş referansı düzeltmesiyle gövde puanı 49/49, alt kol 49/49, üst kol 41/49, toplam 44/49 karede aynı çıkar. Toplam puan her karede **en fazla 1 puan** farklıdır.
- **Tekrar sayısı:** squat videosunda 4, stoop videosunda 6 tekrar doğru bulundu.
- **Sessiz hata:** şiddetli yağmurda bel açısı 42,0° yerine 22,2° ölçüldü (ham değerler; yukarıdaki ekranda dik duruş düzeltmesiyle 48° ve 29°), program yine de yüksek güven bildirdi.

## Sınırlar ve dürüst notlar

- **Tek kamera, 2 boyutlu analiz.** Kişi yandan ve sabit kamerayla çekilmeli. Boyun, bilek, yük ve kavrama gibi maddeler görüntüden ölçülmez, kullanıcı girer.
- **Dik duruş referansı gerekir.** Kameranın eğimini düzeltmek için videoda kişinin dik durduğu sakin bir bölüm aranır; bulunamazsa ekranda yazar.
- **Küçük örneklem.** 3 video, 1 kişi, 49 kare. Sonuçlar bir genel doğruluk iddiası değil, ön testin sonucudur.
- **REBA Tablo C'nin bir sütunu** (Puan B = 12) kaynaktan okunamadı; yaygın değerler yazıldı ([`DECISIONS.md`](DECISIONS.md)).
- **Yayın sürümünde sayılar özgün videolara göre biraz farklıdır** (aşağıya bakın).

## Bu depodaki yayın sürümü (`deploy` dalı)

Bu dal Streamlit Community Cloud'da yayınlamak için hazırlanmıştır:

- Videolar **yüzleri kalıcı bulanıklaştırılmış, 720p/30 fps** kopyalardır (`videos/`).
- Poz çıkarımı önceden hesaplandı (`app_cache/`); bulutta yeniden çalışmaz.
- **Video yükleme kapalıdır**; yalnızca dört hazır video seçilebilir.
- Poz noktaları bu videolardan yeniden çıkarıldığı için açılar özgün videolardan birkaç derece farklıdır. Yukarıdaki ön test sayıları özgün videolara aittir. Ayrıntı: [`DEPLOY.md`](DEPLOY.md).

## Kendi bilgisayarınızda çalıştırma

Python 3.12 veya 3.13 gerekir.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\streamlit run app/app.py
```

Tarayıcıda `http://localhost:8501` açılır. Her şey depoyla birlikte gelir (videolar, model, önbellek).

Testler (109 test):

```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest
```

> `requirements.txt` depo kökünden kurulmalıdır (`vendor/` altındaki yer tutucu paketi bulması için). Neden gerektiği `DEPLOY.md`'de.

## Klasörler

| Yol | İçerik |
|---|---|
| `app/` | Streamlit uygulaması (`app.py`) ve açılış sayfası |
| `src/` | Açı hesabı, REBA (`reba.py`), standart zaman (`standard_time.py`), poz çıkarımı |
| `tests/` | pytest testleri |
| `videos/`, `app_cache/`, `models/` | Hazır videolar, poz önbelleği, MediaPipe modeli |
| `outputs/final/` | Final sonuçları, grafikler ve ekran görüntüleri |
| `DECISIONS.md` | Belirsiz durumlarda verilen kararlar |
| `DEPLOY.md` | Yayın notları |

## Kaynaklar

- Hignett, S., & McAtamney, L. (2000). Rapid Entire Body Assessment (REBA). *Applied Ergonomics*, 31(2), 201–205.
- Kanawaty, G. (Ed.). (1992). *Introduction to Work Study* (4th ed.). International Labour Office.
- MediaPipe Pose Landmarker, Google.
