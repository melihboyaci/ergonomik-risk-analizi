# Sade arayüz ekran görüntüleri: dinleyici bu ekranda ne anlar?

`scripts/app_screenshots.py` ile 1920×1080 (projektör boyu) çekildi. Ayarlar varsayılandır: dik duruş referansı "en sakin dik bölüm", yüzler bulanık. Sayılar ekranda görünen değerlerdir. Bel, kol ve diz kartlarındaki renkler madde puanıdır (1–4); risk kelimeleri yalnızca REBA sonuç kartında geçer.

| Ekran | Adres | Dinleyici bu ekranda ne anlar? (tek cümle) |
|---|---|---|
| [0_acilis.png](0_acilis.png) (tüm sayfa) · [0a_acilis_ilk_ekran.png](0a_acilis_ilk_ekran.png) (ilk görünen 1920×1080) | `?adim=giris` | Bu araç, telefon videosundan duruşu ölçüp riski ve işin süresini hesaplıyor, ön testte elle ölçümle yakın sonuç verdi; son kararı ise kullanıcı veriyor. |
| [1_video_sec.png](1_video_sec.png) | `?adim=video&video=squat.mp4` | Analiz için kişinin yandan ve tam boy çekildiği bir video seçiliyor. |
| [2_durusa_bak.png](2_durusa_bak.png) | `?adim=durus&video=stoop.mp4&kare=968` | Kişi bu anda belini 101° eğmiş (bel puanı 4/4, kırmızı) ve videonun %36 kadarında beli 20°'den fazla eğik. |
| [3_risk_puani.png](3_risk_puani.png) | `?adim=risk&video=squat.mp4` | Program en riskli anı kendisi buldu; birkaç soru yanıtlanınca bu duruş REBA 6/15 alıyor, yani "orta risk, önlem gerekli". |
| [3b_risk_puani_stoop.png](3b_risk_puani_stoop.png) | `?adim=risk&video=stoop.mp4` | Kişi öne eğilip kolunu sarkıttığı için program kol puanından 1 düşmeyi öneriyor; diz sorusu yanıtlanınca puan çıkacak. |
| [4_is_suresi.png](4_is_suresi.png) | `?adim=sure&video=squat.mp4` | Video 4 tekrar içeriyor, ilk 3'ü tam çevrim (sonuncusu "eksik çevrim" diye işaretli, ortalamaya girmiyor); bir tekrar ortalama 6,8 s sürüyor (belin eğik geçen kısmı 2,9 s), mola payı eklenince standart süre 7,8 s. |
| [5_zor_kosullar.png](5_zor_kosullar.png) | `?adim=zor&video=squat.mp4&kare=168&yagmur=Çok` | Şiddetli yağmurda program beli 48° yerine 29° ölçüyor ama hâlâ emin görünüyor; yani program yanıldığını her zaman bilmez. |

Notlar:
- 3. ekranda squat'ın en riskli anında diz ölçülebildiği için "Dizler bükülü mü?" sorusunda program önerisi ("Çok bükülü") işaretli gelir. Stoop'ta en riskli anda diz ölçülemez; sonuç kartı yanıt bekler.
- 5. ekrandaki açılar dik duruş referansına göre düzeltilmiştir: ham değerler 42,0° ve 22,2° (sonuclar.md, sessiz hata örneği), squat'ın referansı −6,4°.
- 3b ekranında "Dizler bükülü mü?" sorusu "Çok bükülü" yanıtlanınca REBA 7 / 15 (orta) çıkar; kol önerisi kaldırılırsa 8 / 15 (yüksek). Tarayıcıda denendi.
