# Ön test özeti: tek kamera ile 2D açı çıkarımı (2026-11-29)

> Bu dosya `src/summary.py` ile üretildi; yalnızca `outputs/` içindeki gerçek çıktıları okur.

## Genel değerlendirme

**Temel ölçüm kullanılabilir:** gövde açısı MAE ≤ 10° (temel 30 karede 4.9°; ek kareler dahil 49 karede 5.0°) ve squat/stoop gövde eğimi eğrileri belirgin biçimde ayrışıyor (maksimum fark 51.6°). Bilinen kısıtlar: bazı karelerde gövde hatası 11.6° ile 10°'yi aşıyor; gövde bias'ı açıya göre işaret değiştiriyor (Bölüm 2); diz açısı stoop'ta güvenilmez (5/5 zirve karesi; Bölüm 3).

Bozulma sonuçları geç/kal olarak değil, **sistemin çalışma sınırları** olarak Bölüm 7'de raporlanır.

| Ölçüt | Sonuç | Eşik | Eşiği kim belirledi |
|---|---|---|---|
| Squat/stoop ayrışması | fark 51.6° | ≥ 20° | Claude önerisi |
| Gövde açısı doğruluğu (elle ölçüm) | MAE: temel 30 karede 4.9°; ek kareler dahil 49 karede 5.0° | ≤ 10° (≥ 20° ciddi) | Sizin |
| Diz açısı, stoop zirve kareleri | 5/5 karede hata > 10° | > 10° = güvenilmez | Claude'un seçimi |
| Üst kol açısı (omuz–kalça–dirsek) | MAE 6.3° (n=49) | eşik belirlenmedi | – |
| Kalibrasyonla REBA gövde puanı uyumu | Bölüm 5 (iki kişi) | eşik belirlenmedi | – |
| Titreme (ham–yumuşak RMS) | 0.31° | ≤ 3° düşük | Claude önerisi |
| Bozulma altında çalışma sınırı | Bölüm 7'ye bakın (geç/kal verilmez) | gövde MAE > 10° veya kayıp > %20 = kırılma | Sizin |

## 1. Squat ve stoop gövde eğimi ayrışıyor mu?

Yumuşatılmış gövde eğimi eğrilerinin **maksimumları arasındaki fark: 51.6°** (daha büyük eğim: stoop). Eşik (20°, Claude önerisi) karşılandı.

| video | maks gövde eğimi (°) | min (°) | maks. REBA bandı | kare >20° (%) | kare >60° (%) |
|---|---|---|---|---|---|
| standing | -0.5 | -7.9 | ≤20° (REBA düşük) | 0 | 0 |
| squat | 48.6 | -10.3 | 20–60° | 36 | 0 |
| stoop | 100.3 | -12.1 | >60° | 34 | 21 |

Ana görsel: `squat_vs_stoop_trunk.png`.

## 2. Elle ölçüme göre doğruluk (doğrulama)

Hata = sistem − manuel (yumuşatılmış sistem açısı). Kareler: her videodan eşit aralıklı 10 kare.

| açı | değerlendirilen kare | MAE (°) | maks. hata (°) | bias = sistem−manuel (°) | hata SD (°) |
|---|---|---|---|---|---|
| gövde | 30 | 4.9 | 8.3 | -4.9 | 1.9 |
| diz | 30 | 6.5 | 41.5 | +2.2 | 11.6 |
| dirsek | 30 | 3.0 | 9.5 | -1.4 | 3.6 |

Video bazlı döküm:

| açı | video | n | MAE (°) | maks. (°) | bias (°) |
|---|---|---|---|---|---|
| gövde | squat | 10 | 3.7 | 6.1 | -3.7 |
| gövde | standing | 10 | 5.6 | 6.4 | -5.6 |
| gövde | stoop | 10 | 5.4 | 8.3 | -5.4 |
| diz | squat | 10 | 3.6 | 10.9 | +0.7 |
| diz | standing | 10 | 3.1 | 6.0 | -0.8 |
| diz | stoop | 10 | 12.9 | 41.5 | +6.8 |
| dirsek | squat | 10 | 3.1 | 9.5 | -2.3 |
| dirsek | standing | 10 | 2.9 | 5.7 | -2.7 |
| dirsek | stoop | 10 | 3.0 | 7.4 | +0.8 |

**Temel kümede (kareler ağırlıkla dinlenme / düşük açı anları) sistematik kayma mı, rastgele hata mı?** Bu değerlendirme yalnızca temel 30 kare için geçerlidir; yüksek açıda tablo değişiyor (aşağıdaki açı aralığı tablosuna bakın).

- Gövde: bias -4.9° / MAE 4.9° (oran 1.00) → ağırlıkla **sistematik** (tek yönlü kayma). Kayma çıkarılırsa kalan dağılım SD 1.9°.
- Diz: bias +2.2° / MAE 6.5° (oran 0.34) → ağırlıkla **rastgele / aykırı değer kaynaklı**.
- Dirsek: bias -1.4° / MAE 3.0° (oran 0.47) → ağırlıkla **rastgele / aykırı değer kaynaklı**.

**Hatası en büyük 3 kare (her açı için)** — görseller nedeni yorumlamadan gösterir (sol: sistem iskeleti, sağ: elle tıklanan noktalar):

| açı | sıra | video | kare | manuel (°) | sistem (°) | hata (°) | görsel |
|---|---|---|---|---|---|---|---|
| gövde | 1 | stoop | 857 | 12.0 | 3.7 | -8.3 | `validation/worst/trunk_rank1_stoop_f00857.png` |
| gövde | 2 | stoop | 1102 | -1.5 | -9.6 | -8.1 | `validation/worst/trunk_rank2_stoop_f01102.png` |
| gövde | 3 | stoop | 367 | 0.8 | -6.8 | -7.7 | `validation/worst/trunk_rank3_stoop_f00367.png` |
| diz | 1 | stoop | 1838 | 4.1 | 45.6 | +41.5 | `validation/worst/knee_rank1_stoop_f01838.png` |
| diz | 2 | stoop | 1102 | 1.1 | 42.0 | +40.9 | `validation/worst/knee_rank2_stoop_f01102.png` |
| diz | 3 | squat | 1052 | 121.7 | 132.7 | +10.9 | `validation/worst/knee_rank3_squat_f01052.png` |
| dirsek | 1 | squat | 1538 | 40.9 | 31.4 | -9.5 | `validation/worst/elbow_rank1_squat_f01538.png` |
| dirsek | 2 | stoop | 2083 | 12.2 | 19.6 | +7.4 | `validation/worst/elbow_rank2_stoop_f02083.png` |
| dirsek | 3 | squat | 1052 | 7.8 | 0.9 | -6.9 | `validation/worst/elbow_rank3_squat_f01052.png` |

**Açı aralığına göre hata** (aralık = elle ölçülen açının kendi değeri; sınırlar 20° ve 60°; "temel" = eşit aralıklı 30 kare, "ek" = yüksek açılı seçilmiş kareler, "birleşik" = ikisi birlikte):

| açı | aralık (manuel açı) | küme | n | MAE (°) | maks. hata (°) | bias (°) | SD (°) |
|---|---|---|---|---|---|---|---|
| gövde | <20° | temel | 21 | 5.6 | 8.3 | -5.6 | 1.3 |
| gövde | 20–60° | temel | 8 | 3.6 | 6.0 | -3.6 | 2.0 |
| gövde | >60° | temel | 1 | 0.0 | 0.0 | +0.0 | – |
| gövde | <20° | ek | 0 | – | – | – | – |
| gövde | 20–60° | ek | 13 | 4.4 | 10.3 | -3.7 | 4.2 |
| gövde | >60° | ek | 6 | 6.9 | 11.6 | +4.7 | 6.2 |
| gövde | <20° | birleşik | 21 | 5.6 | 8.3 | -5.6 | 1.3 |
| gövde | 20–60° | birleşik | 21 | 4.1 | 10.3 | -3.6 | 3.4 |
| gövde | >60° | birleşik | 7 | 5.9 | 11.6 | +4.0 | 6.0 |
| diz | <20° | temel | 26 | 6.7 | 41.5 | +2.3 | 12.2 |
| diz | 20–60° | temel | 0 | – | – | – | – |
| diz | >60° | temel | 4 | 5.2 | 10.9 | +1.5 | 7.0 |
| diz | <20° | ek | 9 | 27.6 | 78.3 | +16.0 | 33.9 |
| diz | 20–60° | ek | 3 | 45.7 | 100.1 | +21.1 | 68.7 |
| diz | >60° | ek | 7 | 3.7 | 13.3 | -0.5 | 6.2 |
| diz | <20° | birleşik | 35 | 12.1 | 78.3 | +5.9 | 20.4 |
| diz | 20–60° | birleşik | 3 | 45.7 | 100.1 | +21.1 | 68.7 |
| diz | >60° | birleşik | 11 | 4.2 | 13.3 | +0.2 | 6.2 |
| dirsek | <20° | temel | 27 | 2.8 | 7.4 | -1.1 | 3.4 |
| dirsek | 20–60° | temel | 3 | 4.5 | 9.5 | -4.1 | 5.2 |
| dirsek | >60° | temel | 0 | – | – | – | – |
| dirsek | <20° | ek | 19 | 2.5 | 10.0 | -1.0 | 3.4 |
| dirsek | 20–60° | ek | 0 | – | – | – | – |
| dirsek | >60° | ek | 0 | – | – | – | – |
| dirsek | <20° | birleşik | 46 | 2.7 | 10.0 | -1.1 | 3.4 |
| dirsek | 20–60° | birleşik | 3 | 4.5 | 9.5 | -4.1 | 5.2 |
| dirsek | >60° | birleşik | 0 | – | – | – | – |

**Gövde bias'ı yüksek açıda işaret değiştiriyor:** <20° aralığında -5.6°, 20–60° aralığında -3.6° (sistem manuelden düşük), >60° aralığında ise +4.0° (sistem manuelden yüksek; ek kümede +4.7°). Yani tek bir sabit kayma değil: gövde eğimi düşük/orta açıda olduğundan az, en yüksek açılarda (stoop zirvesi) olduğundan fazla ölçülüyor. Nedeni bu raporda araştırılmadı.

**Ek karelerde hatası en büyük 3 gövde ve 3 diz karesi** (görseller nedeni yorumlamadan gösterir; sol: sistem iskeleti, sağ: elle tıklanan noktalar):

| açı | sıra | video | kare | grup | manuel (°) | sistem (°) | hata (°) | görsel |
|---|---|---|---|---|---|---|---|---|
| gövde | 1 | stoop | 204 | peak | 88.7 | 100.3 | +11.6 | `validation/extra/worst/trunk_rank1_stoop_f00204.png` |
| gövde | 2 | stoop | 508 | mid20_60 | 41.2 | 30.9 | -10.3 | `validation/extra/worst/trunk_rank2_stoop_f00508.png` |
| gövde | 3 | stoop | 1041 | mid20_60 | 31.1 | 21.9 | -9.2 | `validation/extra/worst/trunk_rank3_stoop_f01041.png` |
| diz | 1 | stoop | 1880 | peak | 21.1 | 121.2 | +100.1 | `validation/extra/worst/knee_rank1_stoop_f01880.png` |
| diz | 2 | stoop | 1428 | peak | 14.7 | 93.0 | +78.3 | `validation/extra/worst/knee_rank2_stoop_f01428.png` |
| diz | 3 | stoop | 204 | peak | 14.9 | 62.7 | +47.8 | `validation/extra/worst/knee_rank3_stoop_f00204.png` |

**Ölçüm tekrarlanabilirliği** (iki elle ölçüm arası fark; sistem hatasının bu düzeyin altına inmesi beklenmez):

| açı | n | ort. mutlak fark (°) | maks. mutlak fark (°) | bias tur2−tur1 (°) |
|---|---|---|---|---|
| gövde | 30 | 1.2 | 2.8 | -0.7 |
| diz | 30 | 4.2 | 9.5 | -3.5 |
| dirsek | 30 | 3.4 | 13.4 | -1.3 |


## 3. Diz açısı stoop'ta 5/5 zirve karesinde güvenilmez

Stoop videosunun gövde eğiminin zirve yaptığı 5 ek karesinde diz bükülmesi: **5/5 karede sistem hatası > 10°** (hata aralığı 32°–100°; eşik Claude'un seçimi). Elle ölçülen diz bükülmesi hepsinde 12–21° (bacaklar düze yakın), sistem 49–121° okuyor.

| kare | gövde (manuel, °) | diz manuel (°) | diz sistem (°) | hata (°) |
|---|---|---|---|---|
| 204 | 89 | 14.9 | 62.7 | +47.8 |
| 968 | 91 | 16.9 | 49.3 | +32.4 |
| 1428 | 87 | 14.7 | 93.0 | +78.3 |
| 1880 | 89 | 21.1 | 121.2 | +100.1 |
| 2286 | 87 | 11.8 | 49.2 | +37.5 |

Temel kümede de stoop diz hatası büyük: MAE 12.9°, maksimum 41.5° (n=10); squat'ta ise diz iyi (Bölüm 2, video bazlı döküm).
Stoop videosunda diz serisinin %9.4'i güvenilmez bulunup interpolasyonla dolduruldu (en uzun boşluk 70 kare); ham–yumuşak RMS 10.6°.

**Sonuç:** gövde ileri eğikken (stoop) diz açısı bu sistemle güvenilir değil. Görseller: `validation/extra/worst/knee_rank*_stoop_*.png`. Nedeni bu raporda araştırılmadı.


## 4. Üst kol açısı (omuz–kalça–dirsek)

**Tanım:** köşe = omuz; gövde ekseni (omuz→kalça) ile üst kol (omuz→dirsek) arasındaki açı, gövdeye göre; kol sarkıyorsa 0°, kişinin baktığı yöne kalkarsa pozitif, geriye giderse negatif (`angles.upper_arm_angle`).

**Doğrulama yöntemi:** referans değer yeni ölçüm gerektirmeden, işaretleme aracının kaydettiği ham tıklama noktalarından (omuz, kalça, dirsek; `annotation_points*.json`) aynı fonksiyonla hesaplandı; sistem değeri landmark dosyalarından, açı hattıyla aynı temizlemeyle (visibility ≥ 0.5, interpolasyon, aynı hareketli ortalama penceresi) hesaplandı. **Referansın omuz ve kalça noktaları gövde açısı referansıyla aynı tıklamalardır; bu iki doğrulama birbirinden tamamen bağımsız değildir.** Üst kol açısı `*_angles.csv` dosyalarına ve grafiklere EKLENMEDİ (mevcut çıktılar değişmesin diye).

Birleşik 49 karede üst kol açısı MAE **6.3°**, maksimum hata 12.3°, bias -2.6°.

| kapsam | küme | n | MAE (°) | maks. hata (°) | bias (°) | SD (°) |
|---|---|---|---|---|---|---|
| all | temel | 30 | 6.1 | 11.7 | -5.3 | 4.1 |
| all | ek | 19 | 6.8 | 12.3 | +1.8 | 7.4 |
| all | birleşik | 49 | 6.3 | 12.3 | -2.6 | 6.6 |
| squat | birleşik | 19 | 5.6 | 10.4 | +0.4 | 6.4 |
| standing | birleşik | 10 | 6.6 | 11.5 | -6.6 | 2.4 |
| stoop | birleşik | 20 | 7.0 | 12.3 | -3.4 | 7.0 |
| aralık <20° | temel | 15 | 6.0 | 11.5 | -5.8 | 2.9 |
| aralık 20–60° | temel | 9 | 8.1 | 11.7 | -8.1 | 2.6 |
| aralık >60° | temel | 6 | 3.2 | 5.2 | +0.0 | 4.1 |
| aralık <20° | ek | 0 | – | – | – | – |
| aralık 20–60° | ek | 3 | 8.8 | 10.7 | -8.8 | 2.3 |
| aralık >60° | ek | 16 | 6.4 | 12.3 | +3.8 | 6.2 |
| aralık <20° | birleşik | 15 | 6.0 | 11.5 | -5.8 | 2.9 |
| aralık 20–60° | birleşik | 12 | 8.3 | 11.7 | -8.3 | 2.4 |
| aralık >60° | birleşik | 22 | 5.5 | 12.3 | +2.7 | 5.9 |


## 5. Kişiye özel kalibrasyon (iki kişi)

**Yöntem:** sistemin aynı kişinin dik duruşunda ölçtüğü ortalama gövde açısı "0°" kabul edilip tüm gövde açılarından çıkarıldı. Bu ofset yalnızca SİSTEMİN kendi verisinden alınır; elle ölçüm kullanılmaz. Kişi 1'de ofset ayrı ayakta duruş klibinden, kişi 2'de (Pexels videosu, başka bir kişi) aynı videonun dik anlarından (sistemin diz < 10° ve |gövde| < 15° olduğu kareler) alındı. REBA gövde puanında "dik" için ±5° tolerans kullanıldı (Claude'un varsayımı).

| kişi | sistem | n | ofset (°) | MAE (°) | maks. hata (°) | bias (°) | REBA gövde puanı aynı (%) |
|---|---|---|---|---|---|---|---|
| kişi 1 (kendi çekimimiz) | ham | 49 | +0.0 | 5.0 | 11.6 | -3.4 | 59 |
| kişi 1 (kendi çekimimiz) | kalibre | 49 | -6.1 | 3.4 | 17.7 | +2.7 | 100 |
| kişi 2 (Pexels) | ham | 14 | +0.0 | 5.9 | 9.7 | -5.9 | 79 |
| kişi 2 (Pexels) | kalibre | 14 | -2.0 | 3.9 | 7.7 | -3.9 | 93 |

- Kalibrasyon REBA gövde puanı uyumunu iki kişide de artırdı: kişi 1'de %59 → %100, kişi 2'de %79 → %93. MAE kişi 1'de 5.0° → 3.4°, kişi 2'de 5.9° → 3.9°.
- Ham sistemin hatası iki kişide de aynı yönde (bias -3.4° ve -5.9°); kayma kişiye özgü değil.
- Ofset kişiden kişiye değişiyor (-6.1° ve -2.0°); kişi 2'de kalibrasyondan sonra -3.9° kayma kalıyor. Kalibrasyon kaymayı azaltıyor, tamamen gidermiyor.
- Yan etki: kişi 1'de en büyük hata 11.6° → 17.7° arttı (stoop zirvesi, sistem zaten fazla okuyordu). REBA'da 60° üstü tek bant olduğu için puan değişmedi.
- Kalibrasyon fikri kişi 1'in verisi görüldükten sonra eklendi; kişi 2'de yalnızca 14 kare var, stoop yok ve ofset aynı videodan alındı. Ayrı bir dik duruş kaydıyla başlayan yeni bir çekimde denenmesi gerekir.


## 6. Titreme ve interpolasyon

| video | açı | doldurulan kare | en uzun boşluk (kare) | ham–yumuşak RMS (°) | titreme ham→yumuşak (°/kare) |
|---|---|---|---|---|---|
| standing | gövde | 0/900 (%0.0) | 0 | 0.12 | 0.08 → 0.04 |
| standing | diz | 0/900 (%0.0) | 0 | 0.22 | 0.19 → 0.07 |
| standing | dirsek | 0/900 (%0.0) | 0 | 0.41 | 0.29 → 0.13 |
| squat | gövde | 0/1619 (%0.0) | 0 | 0.31 | 0.34 → 0.29 |
| squat | diz | 0/1619 (%0.0) | 0 | 0.58 | 0.77 → 0.67 |
| squat | dirsek | 0/1619 (%0.0) | 0 | 0.88 | 0.70 → 0.31 |
| stoop | gövde | 0/2451 (%0.0) | 0 | 0.31 | 0.56 → 0.52 |
| stoop | diz | 231/2451 (%9.4) | 70 | 10.64 | 3.60 → 1.19 |
| stoop | dirsek | 0/2451 (%0.0) | 0 | 0.57 | 0.44 → 0.20 |

Gövde için en büyük ham–yumuşak RMS farkı **0.31°** → titreme **düşük** (eşikler Claude önerisi: ≤3° düşük, ≤6° orta). Doldurulan kare oranı en fazla %9.4.
Durağan duruş videosunda yumuşatılmış gövde açısının standart sapması **1.21°** (gerçek hareket ≈ 0 olduğundan kalan titreme/gürültünün üst sınırı).

## 7. Sistemin çalışma sınırları (görüntü bozulmaları)

Test videosu: `squat.mp4`; işlenen kare 420 (etkin 30 fps, kare atlama 2, ilk 14.0 s), uzun kenar 960 px, bozulma tohumu 42. Temiz referansta landmark kaybı %0.0.

**Kırılma noktası** = o türde şiddet arttıkça ilk kez gövde sapması (MAE) > 10° veya landmark kaybı > %20 olan seviye (sizin önerdiğiniz eşik). "Uç durum" seviyeleri bu aramaya katılmaz. Sapma = temiz videoya göre tutarlılık; doğruluk değildir. Kayıp yüksekse MAE yalnızca iki videoda da geçerli kalan karelerde hesaplanır (kalan oran "geçerli gövde (%)" sütununda).

| bozulma | denenen seviye | kırılma noktası (ilk güvenilmez seviye) | gerekçe | uç durum |
|---|---|---|---|---|
| Gaussian blur | 3 | **kırılmadı** (denenen aralıkta) |  | – |
| Karartma (gamma) | 3 | **kırılmadı** (denenen aralıkta) |  | – |
| Gaussian gürültü | 3 | std=0.3 | landmark kaybı %32 > %20 | – |
| Siyah blok | 3 | **kırılmadı** (denenen aralıkta) |  | – |
| Sis | 5 | fog=0.6, alpha=0.16 | landmark kaybı %87 > %20 | fog=1.0, alpha=0.4 (uç durum): kırılıyor |
| Yağmur | 3 | **kırılmadı** (denenen aralıkta) |  | – |

Şiddet–hata grafiği: `degradation/degradation_plot.png` (halka = kırılma noktası); örnek kareler: `degradation/degradation_examples.png`.

**Tüm varyantlar:**

| bozulma | seviye | parametre | landmark kaybı (%) | geçerli gövde (%) | MAE gövde (°) | MAE diz (°) | MAE dirsek (°) | sessiz hata (vis≥0.8) | sessiz hata (vis≥0.5) |
|---|---|---|---|---|---|---|---|---|---|
| Gaussian blur | 1 | sigma=2 | 0.0 | 100.0 | 0.5 | 1.2 | 1.2 | 0 | 0 |
| Gaussian blur | 2 | sigma=5 | 0.0 | 100.0 | 1.5 | 2.7 | 2.7 | 0 | 0 |
| Gaussian blur | 3 | sigma=10 | 0.0 | 100.0 | 2.4 | 10.7 | 5.5 | 1 | 1 |
| Karartma (gamma) | 1 | gamma=2 | 0.0 | 100.0 | 0.7 | 1.3 | 2.1 | 0 | 0 |
| Karartma (gamma) | 2 | gamma=3.5 | 0.0 | 100.0 | 1.3 | 2.0 | 2.7 | 0 | 0 |
| Karartma (gamma) | 3 | gamma=5 | 0.0 | 100.0 | 2.2 | 2.5 | 4.3 | 2 | 2 |
| Gaussian gürültü | 1 | std=0.05 | 0.0 | 100.0 | 0.7 | 1.2 | 1.8 | 0 | 0 |
| Gaussian gürültü | 2 | std=0.15 | 0.2 | 99.8 | 2.2 | 4.5 | 5.7 | 3 | 3 |
| Gaussian gürültü | 3 | std=0.3 | 32.4 | 67.6 | 4.6 | 16.0 | 11.0 | 16 | 16 |
| Siyah blok | 1 | 2 blok, kenar %10 | 0.0 | 100.0 | 0.7 | 1.5 | 1.9 | 0 | 0 |
| Siyah blok | 2 | 4 blok, kenar %15 | 0.0 | 100.0 | 2.0 | 5.3 | 6.1 | 1 | 1 |
| Siyah blok | 3 | 6 blok, kenar %20 | 3.3 | 96.7 | 4.0 | 12.2 | 18.8 | 31 | 31 |
| Sis | 1 | fog=0.3, alpha=0.08 | 0.0 | 100.0 | 1.3 | 2.1 | 3.4 | 0 | 0 |
| Sis | 2 | fog=0.4, alpha=0.1 | 0.0 | 100.0 | 2.2 | 5.4 | 6.6 | 0 | 0 |
| Sis | 3 | fog=0.5, alpha=0.12 | 2.6 | 97.4 | 2.5 | 13.1 | 8.0 | 18 | 18 |
| Sis | 4 | fog=0.6, alpha=0.16 | 86.7 | 13.3 | 6.9 | 3.6 | 6.3 | 6 | 6 |
| Sis | 5 | fog=0.65, alpha=0.2 | 99.5 | 0.5 | 50.6 | 87.2 | – | 2 | 2 |
| Sis | 6 (uç) | fog=1.0, alpha=0.4 (uç durum) | 93.6 | 6.4 | 64.2 | 49.1 | 62.3 | 27 | 27 |
| Yağmur | 1 | drizzle | 0.5 | 99.5 | 3.7 | 8.8 | 13.4 | 39 | 39 |
| Yağmur | 2 | heavy | 1.9 | 98.1 | 5.3 | 9.2 | 19.4 | 80 | 80 |
| Yağmur | 3 | torrential | 1.4 | 98.6 | 5.4 | 7.5 | 21.5 | 90 | 90 |

Taraf/bakış yönü tahmini temizden FARKLI çıkan varyantlar (gövde işareti ters dönebilir): Sis / fog=0.65, alpha=0.2; Sis / fog=1.0, alpha=0.4 (uç durum).

### Sessiz hata bulgusu

Tanım: sistem yüksek güven verdiği (omuz ve kalça visibility ≥ 0.8) halde gövde açısı temizden > 10° sapan kare. Referans temiz videodur (doğruluk değil, tutarlılık); temizdeki hata payı ayrıca doğrulamada ölçüldü.

**Bulundu:** toplam 316 kare yüksek güvenle (≥ 0.8), 316 kare geçerli sayılan güvenle (≥ 0.5) yanlış açı üretti. Sistem bu karelerde "emin" göründüğü için visibility ile filtreleme bunları yakalamaz.

| bozulma | parametre | yüksek güvenli (≥0.8) sessiz hata kare | geçerli (≥0.5) sessiz hata kare | oran (yüksek güvenli / karşılaştırılan) | karşılaştırılan kare | maks. gövde sapması (°) |
|---|---|---|---|---|---|---|
| Gaussian blur | sigma=10 | 1 | 1 | %0.2 | 420 | 10.6 |
| Karartma (gamma) | gamma=5 | 2 | 2 | %0.5 | 420 | 10.3 |
| Gaussian gürültü | std=0.15 | 3 | 3 | %0.7 | 419 | 16.1 |
| Gaussian gürültü | std=0.3 | 16 | 16 | %5.6 | 284 | 178.9 |
| Siyah blok | 4 blok, kenar %15 | 1 | 1 | %0.2 | 420 | 12.1 |
| Siyah blok | 6 blok, kenar %20 | 31 | 31 | %7.6 | 406 | 30.6 |
| Sis | fog=0.5, alpha=0.12 | 18 | 18 | %4.4 | 409 | 17.3 |
| Sis | fog=0.6, alpha=0.16 | 6 | 6 | %10.7 | 56 | 49.1 |
| Sis | fog=0.65, alpha=0.2 | 2 | 2 | %100.0 | 2 | 50.8 |
| Sis | fog=1.0, alpha=0.4 (uç durum) | 27 | 27 | %100.0 | 27 | 103.5 |
| Yağmur | drizzle | 39 | 39 | %9.3 | 418 | 20.9 |
| Yağmur | heavy | 80 | 80 | %19.4 | 412 | 46.1 |
| Yağmur | torrential | 90 | 90 | %21.7 | 414 | 27.1 |

**Not:** kırılma noktası *ortalama* sapmaya (MAE) bakar; kırılma noktası bulunmayan türlerde bile kare bazında sessiz hata olabilir: Siyah blok (en kötü seviyede kareların %7.6'i); Yağmur (en kötü seviyede kareların %21.7'i). Ortalama düşük kalsa da bu karelerde açı yanlıştır.

Örnek kare: `degradation/silent_error_example.png` — Gaussian gürültü / std=0.3, işlenen kare 7, temizden sapma 178.9° (yeniden üretilen: 178.9°, min. visibility 1.00).


## Eşikler: hangisini kim belirledi

| Eşik / karar | Değer | Kaynak |
|---|---|---|
| Gövde açısı hatası | MAE ≤ 10° kullanılabilir; ≥ 20° ciddi sorun | **Sizin** (ilk görev metni) |
| Doğrulama kareleri | Her videodan eşit aralıklı 10 kare; sistem−manuel işaretli hata | **Sizin** (ilk görev metni / bu turdaki talimat) |
| Ek doğrulama kareleri | Her videoda gövde eğimi zirvesinden ~5 + 20–60° aralığından ~5 kare; kareler ≥ 1 s ayrık, temel karelerden ≥ 0,25 s uzak; gövde eğimi 20°'ye ulaşmayan video (standing) atlanır | İçerik (~5 + ~5) **sizin** isteğiniz; ayrım/uzaklık parametreleri **Claude'un** seçimi |
| Açı aralığı sınırları | <20°, 20–60°, >60° (elle ölçülen açının kendi değerine göre) | **Sizin** (talimat) |
| Diz "güvenilmez" sayımı | diz sapması > 10° olan kare | **Claude'un** seçimi (diz için eşik verilmemişti) |
| Üst kol açısı tanımı | köşe omuz; gövde ekseni (omuz→kalça) ile üst kol (omuz→dirsek); öne + | Noktalar (omuz–kalça–dirsek) **sizin** isteğiniz; işaret/tanım **Claude'un** |
| Kırılma noktası | gövde sapması (MAE) > 10° **veya** landmark kaybı > %20 | **Sizin** önerdiğiniz eşik (bu turdaki talimat) |
| Sessiz hata: sapma | tek karede gövde sapması > 10° (kırılma eşiğiyle aynı değer) | 10° **sizin** eşiğiniz; sessiz hata tanımı Claude'un |
| Sessiz hata: yüksek güven | gövde noktalarının min. visibility ≥ 0.8 | **Claude'un** seçimi |
| Landmark geçerliliği | visibility ≥ 0.5 altı kare NaN sayılır, interpolasyonla doldurulur | **Claude'un** seçimi |
| Squat/stoop ayrışması | maks. gövde eğimi farkı ≥ 20° | **Claude'un** önerisi (görevde sayı verilmemişti: "belirgin ayrışmalı") |
| Titreme | ham–yumuşak RMS ≤ 3° düşük, ≤ 6° orta | **Claude'un** önerisi |
| Doldurulan kare uyarısı | > %10 | **Claude'un** önerisi |
| Sistematik / rastgele ayrımı | mutlak bias ≥ 0.5 × MAE ise hata ağırlıkla sistematik (betimleyici) | **Claude'un** önerisi |
| Hareketli ortalama penceresi | 9 kare (60 fps videolar; ≈0,15 s); bozulma testinde 5 kare (30 fps etkin) | **Claude'un** seçimi |
| Bozulma seviyeleri | Parametreler Claude'un seçimi; sis kademeleri gözle kalibre edildi; "uç durum" ayrımı | Kademeleri **Claude** seçti; sis için ayrı uç durum etiketi **sizin** isteğiniz |
| Kişiye özel kalibrasyon | Sistemin dik duruştaki ortalama gövde açısı 0° kabul edilir; REBA gövde puanında dik = ±5° | **Claude'un** önerisi ve varsayımı |
| Kaldırıldı | "Orta seviyede ≥ %50 landmark kaybı = KAL" kuralı | Claude koymuştu; **sizin ölçütünüz olmadığı için kaldırıldı** |

## Sınırlamalar

- Tek kamera, 2D (x–y): kameraya dik olmayan hareketlerde perspektif/paralaks hatası olur; z kullanılmadı.
- Tek kişi, tek ortam, tek giysi; sonuçlar bu çekime özgüdür. Elle ölçüm de kesin değildir (eklem merkezi giysi altında seçiliyor); ölçüm tekrarlanabilirliği aynı kişinin iki turuyla ölçüldü; ikinci bir değerlendirici yok.
- Temel kümedeki 10 eşit aralıklı karenin önemli bir kısmı dinlenme anına denk geliyor; bu yüzden yüksek açılı ek kareler eklendi.
- **Seçim yanlılığı olabilir:** ek kareler, sistemin KENDİ yumuşatılmış gövde açısına göre (zirve ve 20–60° aralığı) seçildi. Sistemin gövde eğimini yüksek okuduğu kareler zirve olarak seçilmiş olabileceğinden, zirve karelerindeki hata (özellikle pozitif bias) olduğundan farklı görünebilir. Açı aralığı tabloları ise ölçülen (manuel) açıya göre bölündü.
- **>60° bandı küçük (n=7):** bu kareler yalnızca stoop videosundan geliyor (squat gövde eğimi ≈ 49°'yi geçmiyor); standing videosunda yüksek açılı kare yok ve atlandı. Yüksek açı bulguları (bias işaret değişimi dahil) düşük örneklemle desteklenmektedir.
- Kalibrasyon testi iki kişiyle sınırlı (kişi 2'de 14 kare, stoop yok, ofset aynı videodan); kalibrasyon fikri kişi 1'in sonuçları görüldükten sonra eklendi.
- Üst kol açısı doğrulamasının referansı, gövde doğrulamasıyla aynı tıklamalardan (omuz, kalça) türetildiği için iki sonuç birbirinden bağımsız değildir.
- Bozulma testi tek videonun ilk saniyelerinde (kare atlamalı) ve kare başına rastgele, sabit tohumlu bozulmalarla yapıldı; kırılma noktaları bu koşullara göre, yalnızca denenen seviye aralığı içinde tanımlıdır ("kırılmadı" = denenen aralıkta).
- Taraf (sol/sağ) ve bakış yönü tüm video için tek değer olarak tahmin edilir; video boyunca yön değiştiren hareketlerde geçerli değildir.
