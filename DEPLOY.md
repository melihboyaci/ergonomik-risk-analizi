# Streamlit Community Cloud'a yayın (deploy dalı)

Bu dal `master`'dan ayrılmıştır; `master`'a dokunulmaz. Farklar:

| Konu | master | deploy |
|---|---|---|
| Videolar | özgün 1080x1920, 60 fps (depoda yok) | `videos/`: yüzü kalıcı bulanık, 720x1280, 30 fps, her biri 3 MB'ın altında |
| Poz çıkarımı | ilk açılışta yerelde çalışır | `app_cache/` depoyla gelir; önbellek yoksa hata verir (yerelde `ERGO_ALLOW_EXTRACT=1`) |
| Video yükleme | var | var (Video seç adımı); hazır videolarda poz çıkarımı kapalı kalır, yalnızca yüklenen videoda açılır |
| Model | `models/*.task` depoda yok | `models/pose_landmarker_full.task` depoda (Zor koşullar adımı kullanır) |
| `requirements.txt` | geniş sürümlü geliştirme listesi | tüm sürümler sabit, `opencv-python-headless`; mediapipe'ın istediği GUI'li `opencv-contrib-python` boş yer tutucu paketle (`vendor/opencv_contrib_stub`) karşılanır, aksi halde iki cv2 çakışıp Cloud'da `import cv2` hata veriyordu. Kurulum depo kökünden yapılmalı |

## Videoları ve önbelleği yeniden üretmek
Özgün videolar yalnızca yerelde durur.

1. `python scripts/make_deploy_videos.py --src <özgün videolar> --landmarks <poz CSV klasörü> --ffmpeg <ffmpeg>`
2. `python scripts/build_pose_cache.py` (videolar değiştiyse zorunlu: önbellek anahtarı dosya adı, boyut ve ilk 1 MB'a bağlıdır)
3. `python scripts/landing_assets.py` açılış sayfasındaki örnek değeri (hero) yeniden üretir; `tests` bunu uygulamayla karşılaştırır.

## Sistem paketleri (`packages.txt`)
Mediapipe'ın Linux kitaplığı (`mediapipe/tasks/c/libmediapipe.so`) `libEGL.so.1` ve `libGLESv2.so.2` ister (wheel'in ELF başlığından okundu): Debian paketleri `libegl1` ve `libgles2`. Bunlar yoksa Cloud'da poz modeli yüklenirken `OSError` verir.

## Sayılar master ile birebir aynı değildir
Poz noktaları yayın videolarından (bulanık yüz, 720p, 30 fps) yeniden çıkarıldığı için açılar ön test sayılarından biraz farklıdır
(denenen: gövde açısı tepe değeri squat 48,6° → 51,2°, stoop 100,3° → 95,0°; dik duruş medyanı −6,3° → −6,9°).
Rapordaki ve `outputs/final/` içindeki sayılar özgün videolardandır; açılış sayfasındaki "Ön testin sonuçları" kartları da onlardır.
Örnek REBA kartı (hero) ise yayın videosundan hesaplanır (bel eğimi 101°, REBA 6 — Orta).
Zor koşullar adımında özgün videodaki "çok yağmur → sessiz hata" bulgusu bu videolarda yağmur/sis/gürültüde "program kişiyi göremiyor" olarak
görünür; sessiz hata bu videoda çok büyük engelle (kare 84) gösterilebilir. Test buna göre uyarlandı.
Kare numaraları (`kare=` adres parametresi, testler) 30 fps içindir; master'daki numaraların yarısıdır.

## Cloud'da yapılacaklar
1. Depoyu GitHub'a gönderin (aşağıdaki not: depo özel olabilir). `git push -u origin deploy`
2. https://share.streamlit.io → **Create app** → **Deploy a public app from GitHub** (özel depoda da aynı ekran).
3. **Repository:** GitHub depo adınız · **Branch:** `deploy` · **Main file path:** `app/app.py`
4. **App URL:** isteğe bağlı alt alan adı.
5. **Advanced settings → Python version:** 3.12 (3.13 de olur; yerelde 3.13.7 ile denendi). Secrets gerekmez.
6. **Deploy.** İlk kurulum mediapipe nedeniyle birkaç dakika sürer. `packages.txt` (libgl1) otomatik kurulur.
7. **Özel uygulama ve izleyici ekleme:** uygulamanın sağ üstündeki **Share** (ya da panodaki uygulamanın **⋮ → Settings → Sharing**) →
   uygulamayı **özel (private)** bırakın, **Invite viewers** alanına izleyicilerin e-posta adreslerini yazın. İzleyiciler o e-posta
   ile (Google/e-posta kodu) giriş yapar. Ücretsiz planda tek özel uygulamaya izin verilir; başkaları için uygulamayı "public" yapmak gerekir.
