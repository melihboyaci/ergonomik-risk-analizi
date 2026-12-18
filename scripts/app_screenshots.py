"""
app_screenshots.py - Çalışan uygulamanın her ekranından görüntü alır (sunum için).

Uygulama ayrı bir terminalde çalışıyor olmalı:
    .venv\\Scripts\\streamlit run app/app.py --server.port 8601 --server.headless true
Sonra:
    python scripts/app_screenshots.py [--port 8601] [--wait 12] [--only 0_acilis]

Edge/Chrome'u başsız (headless) açar ve Chrome DevTools Protocol ile her ekrana gider; sayfa yüklendikten sonra
görüntüyü outputs/final/figures/ui/<n>_<ekran>.png olarak kaydeder (1920x1080, projektör boyu). Ek paket gerekmez.
Eski sekmeli arayüzün görüntüleri (outputs/final/figures/ekran_*.png) olduğu gibi bırakılır.
"""
import argparse
import base64
import json
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
from pathlib import Path

from websockets.sync.client import connect

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs" / "final" / "figures" / "ui"
BROWSERS = [r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe"]
SHOTS = [  # (dosya, sorgu parametreleri) — varsayılan ayarlar (kalibrasyon: en sakin dik bölüm)
    ("0_acilis", {"adim": "giris"}, "tam"),          # açılış: tüm sayfa (uzun)
    ("0a_acilis_ilk_ekran", {"adim": "giris"}),      # açılış: projektörde ilk görünen 1920x1080
    ("1_video_sec", {"adim": "video", "video": "squat.mp4"}),
    ("2_durusa_bak", {"adim": "durus", "video": "stoop.mp4", "kare": "968"}),
    ("3_risk_puani", {"adim": "risk", "video": "squat.mp4"}),
    ("3b_risk_puani_stoop", {"adim": "risk", "video": "stoop.mp4"}),
    ("4_is_suresi", {"adim": "sure", "video": "squat.mp4"}),
    ("5_zor_kosullar", {"adim": "zor", "video": "squat.mp4", "kare": "168", "yagmur": "Çok"}),
]


def find_browser():
    for b in BROWSERS:
        if Path(b).exists():
            return b
    return shutil.which("msedge") or shutil.which("chrome")


def capture(ws_url, url, path, width, height, wait, full=False):
    with connect(ws_url, max_size=64 * 1024 * 1024, open_timeout=20) as ws:
        _capture(ws, url, path, width, height, wait, full)


def _capture(ws, url, path, width, height, wait, full=False):
    msg_id = 0

    def call(method, **params):
        nonlocal msg_id
        msg_id += 1
        ws.send(json.dumps({"id": msg_id, "method": method, "params": params}))
        while True:
            m = json.loads(ws.recv(timeout=120))
            if m.get("id") == msg_id:
                return m.get("result", {})

    call("Page.enable")
    call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False)
    call("Page.navigate", url=url)
    t0 = time.time()
    # hazır: ana alan çizildi, "çalışıyor" göstergesi ve döner simge yok
    ready_js = ("!!document.querySelector('[data-testid=\"stMain\"]') && "
                "!document.querySelector('[data-testid=\"stStatusWidget\"]') && "
                "!document.querySelector('[data-testid=\"stSpinner\"]')")
    while time.time() - t0 < wait + 60:
        r = call("Runtime.evaluate", expression=ready_js, returnByValue=True)
        if r.get("result", {}).get("value") and time.time() - t0 > wait:
            break
        time.sleep(1)
    time.sleep(2)
    if full:   # içerik kendi kaydırma alanında: pencereyi içerik yüksekliğine uzat
        h = call("Runtime.evaluate", returnByValue=True,
                 expression="document.querySelector('[data-testid=\"stMain\"]').scrollHeight")["result"]["value"]
        call("Emulation.setDeviceMetricsOverride", width=width, height=int(h), deviceScaleFactor=1, mobile=False)
        time.sleep(3)
    shot = call("Page.captureScreenshot", format="png")
    path.write_bytes(base64.b64decode(shot["data"]))


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8601)
    ap.add_argument("--wait", type=float, default=12, help="her sayfada en az bekleme (s)")
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--only", help="yalnızca bu adlı ekranı çek (ör. 0_acilis)")
    args = ap.parse_args(argv)
    shots = [s for s in SHOTS if args.only in (None, s[0])]
    if not shots:
        print(f"Bilinmeyen ekran: {args.only}")
        return 1
    browser = find_browser()
    if not browser:
        print("Edge veya Chrome bulunamadı.")
        return 1
    try:
        urllib.request.urlopen(f"http://localhost:{args.port}/", timeout=5)
    except OSError:
        print(f"Uygulama localhost:{args.port} adresinde çalışmıyor; önce streamlit'i başlatın.")
        return 1
    OUT.mkdir(parents=True, exist_ok=True)
    debug_port = 9333
    profile = tempfile.mkdtemp(prefix="ergo_shot_")
    proc = subprocess.Popen([browser, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                             f"--remote-debugging-port={debug_port}", f"--user-data-dir={profile}",
                             f"--window-size={args.width},{args.height}", "about:blank"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(30):
            try:
                pages = json.loads(urllib.request.urlopen(f"http://localhost:{debug_port}/json", timeout=2).read())
                ws_url = next(p["webSocketDebuggerUrl"] for p in pages if p.get("type") == "page")
                break
            except (OSError, StopIteration, ValueError):
                time.sleep(0.5)
        else:
            print("Tarayıcıya bağlanılamadı.")
            return 1
        for name, q, *rest in shots:
            url = f"http://localhost:{args.port}/?{urllib.parse.urlencode(q)}"
            path = OUT / f"{name}.png"
            capture(ws_url, url, path, args.width, args.height, args.wait, full=bool(rest))
            print(f"{path.name}  <- {url}")
    finally:
        proc.terminate()
        shutil.rmtree(profile, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
