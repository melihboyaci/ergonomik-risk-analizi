"""
build_pose_cache.py - videos/ içindeki her video için poz çıkarımını yerelde çalıştırıp app_cache/ altına yazar.
Yayın dalında uygulama bulutta poz çıkarımı yapmaz; bu önbellek depoyla birlikte gider.

Önbellek anahtarı dosya adı + boyut + ilk 1 MB'a bağlıdır: videolar yeniden üretilirse bu betik yeniden çalıştırılmalı.
Kullanım:  python scripts/build_pose_cache.py
"""
import os
import sys
from pathlib import Path

os.environ["ERGO_ALLOW_EXTRACT"] = "1"
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import analysis as an  # noqa: E402
from common import VIDEO_EXTS, VIDEOS  # noqa: E402

for p in sorted(VIDEOS.iterdir()):
    if p.suffix.lower() in VIDEO_EXTS:
        lm, meta, source = an.load_or_extract(p)
        print(f"{p.name}: {len(lm)} kare, {meta['fps']:.0f} fps, taraf={meta['side']}, güvenilir={meta['reliable']} ({source})")
