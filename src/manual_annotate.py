"""
manual_annotate.py - outputs/validation/ karelerinde elle (KÖR) eklem işaretleme aracı.

Her karede önce kişinin baktığı yönü, sonra eklem noktalarını tıklarsınız; açılar angles.py'daki
AYNI fonksiyonlarla hesaplanır (gövde eğimi işaretli, diz/dirsek bükülmesi = 180° - iç açı).
Sistemin açıları (…_sys_*) hiçbir yerde okunmaz/gösterilmez; ekranda sizin hesaplanan açınız da gösterilmez.

TIKLAMA SIRASI (karedeki kameraya yakın taraf, eklem MERKEZİ):
  1) omuz  2) kalça           -> zorunlu (gövde eğimi)
  3) diz   4) ayak bileği     -> isteğe bağlı (diz bükülmesi)
  5) dirsek 6) bilek          -> isteğe bağlı (dirsek bükülmesi)

TUŞLAR
  ←  →  (veya a / d)  bakış yönü (yalnızca yön sorulurken)   s  isteğe bağlı grubu atla (diz+ayak bileği / dirsek+bilek)
  u  son adımı geri al        r  kareyi baştan yap            n  kareyi tamamen boş geç
  Enter  kareyi kaydet, sonrakine geç                          b  önceki kareye dön (düzeltmek için)
  fare tekerleği, + / - veya z / x  zoom (imlecin altındaki nokta sabit kalır)   0  ekrana sığdır
  pencere kenarından sürükleyerek pencerenin kendisi de büyütülüp küçültülebilir
  oklar (işaretleme sırasında) veya SAĞ TUŞ + sürükle  kaydır   q / Esc  çık (kaydedilenler korunur)

TURLAR VE DEVAM
  --round 1 (varsayılan) sonuçları *_manual_deg sütunlarına, --round 2 *_manual2_deg sütunlarına yazar
  (ölçüm tekrarlanabilirliği için). 2. turda 1. turun noktaları ASLA gösterilmez; --shuffle kareleri
  karıştırır (sabit tohum), böylece önceki yerleşimi hatırlamak zorlaşır.
  Tıklanan ham koordinatlar outputs/validation/annotation_points.json'a her karede kaydedilir;
  araç yeniden açılınca ilk bitmemiş kareden devam eder. CSV bu dosyadan senkronlanır.
  manual_angles.csv Excel'de açıksa yazılamaz; kapatıp bir kare daha kaydetmeniz yeterli (veri JSON'da güvende).

EK GRUP: `--group extra` yüksek açılı ek kareleri (outputs/validation/extra/) işaretler; sonuçlar manual_angles_extra.csv ve
  annotation_points_extra.json'a yazılır, temel grubun dosyalarına dokunulmaz.

Kullanım:  python src/manual_annotate.py [--group extra] [--round 2] [--shuffle] [--start N] [--videos squat stoop]
"""
import argparse
import io
import json
import os
import random
import sys

import cv2
import numpy as np
import pandas as pd

from angles import interior_angle, trunk_angle
from common import ANGLES, OUT

VAL_DIR = OUT / "validation"
# Varsayılan = temel grup. `--group extra` bunları ek grubun dosyalarına çevirir (temel grubun dosyalarına dokunulmaz).
IMG_DIR = VAL_DIR
CSV_PATH = VAL_DIR / "manual_angles.csv"
SIDECAR = VAL_DIR / "annotation_points.json"

GROUPS = {"trunk": ("shoulder", "hip"), "knee": ("knee", "ankle"), "elbow": ("elbow", "wrist")}
STEPS = [(g, p) for g, parts in GROUPS.items() for p in parts]
PROMPT = {"shoulder": "OMUZ", "hip": "KALCA", "knee": "DIZ", "ankle": "AYAK BILEGI", "elbow": "DIRSEK", "wrist": "BILEK"}
TAG = {"shoulder": "S", "hip": "H", "knee": "K", "ankle": "A", "elbow": "E", "wrist": "W"}
COLOR = {"trunk": (60, 120, 235), "knee": (122, 175, 27), "elbow": (214, 120, 42)}   # BGR
CHAINS = [("shoulder", "hip"), ("hip", "knee"), ("knee", "ankle"), ("shoulder", "elbow"), ("elbow", "wrist")]
LEFT, RIGHT, UP, DOWN = {2424832, 65361}, {2555904, 65363}, {2490368, 65362}, {2621440, 65364}
BAR_H = 96            # üstteki bilgi çubuğunun yüksekliği (piksel)
MAX_ZOOM = 10.0


# ------------------------------------------------------------------ kare durumu
class FrameState:
    """Tek karenin işaretleme durumu: bakış yönü, tıklanan noktalar, atlanan gruplar, geri-al geçmişi."""

    def __init__(self):
        self.facing = None            # +1 sağa, -1 sola
        self.points = {}              # parça adı -> (x, y) orijinal piksel
        self.skipped = set()          # atlanan isteğe bağlı gruplar
        self.skip_all = False         # kare tamamen boş geçildi
        self.history = []

    def next_step(self):
        """'facing', (grup, parça) ya da None (kare tamam)."""
        if self.skip_all:
            return None
        if self.facing is None:
            return "facing"
        for g, p in STEPS:
            if g not in self.skipped and p not in self.points:
                return (g, p)
        return None

    def set_facing(self, sign):
        self.facing = sign
        self.history.append(("facing",))

    def click(self, xy):
        step = self.next_step()
        if isinstance(step, tuple):
            self.points[step[1]] = (round(float(xy[0]), 1), round(float(xy[1]), 1))
            self.history.append(("click", step[1]))

    def skip_group(self):
        """İsteğe bağlı grubu atlar (varsa o gruptaki tıklamalar silinir; geri alınabilir). Zorunlu gövde atlanamaz."""
        step = self.next_step()
        if not isinstance(step, tuple) or step[0] == "trunk":
            return False
        g = step[0]
        removed = {p: self.points.pop(p) for p in GROUPS[g] if p in self.points}
        self.skipped.add(g)
        self.history.append(("skip", g, removed))
        return True

    def undo(self):
        if not self.history:
            return
        act = self.history.pop()
        if act[0] == "click":
            self.points.pop(act[1], None)
        elif act[0] == "skip":
            self.skipped.discard(act[1])
            self.points.update(act[2])
        else:
            self.facing = None

    def reset(self):
        self.__init__()

    def angles(self):
        """angles.py'daki fonksiyonlarla açılar (hesaplanamayanlar NaN)."""
        P = {k: np.array([v], float) for k, v in self.points.items()}
        out = {a: float("nan") for a in ANGLES}
        if self.skip_all or self.facing is None:
            return out
        if "shoulder" in P and "hip" in P:
            out["trunk"] = float(trunk_angle(P["shoulder"], P["hip"], self.facing)[0])
        if all(k in P for k in ("hip", "knee", "ankle")):
            out["knee"] = float(180 - interior_angle(P["hip"], P["knee"], P["ankle"])[0])
        if all(k in P for k in ("shoulder", "elbow", "wrist")):
            out["elbow"] = float(180 - interior_angle(P["shoulder"], P["elbow"], P["wrist"])[0])
        return out

    def to_json(self):
        return {"done": True, "skipped_all": self.skip_all, "facing": self.facing,
                "points": {k: list(v) for k, v in self.points.items()}, "skipped_groups": sorted(self.skipped)}

    @classmethod
    def from_json(cls, d):
        s = cls()
        s.skip_all, s.facing = d.get("skipped_all", False), d.get("facing")
        if s.facing is not None:
            s.history.append(("facing",))
        s.points = {k: tuple(v) for k, v in d.get("points", {}).items()}
        s.history += [("click", p) for _, p in STEPS if p in s.points]
        s.skipped = set(d.get("skipped_groups", []))
        s.history += [("skip", g, {}) for g in sorted(s.skipped)]
        return s


# ------------------------------------------------------------------ kayıt (JSON + CSV)
def read_raw_csv(path):
    """manual_angles.csv'yi HÜCRELERİ DEĞİŞTİRMEDEN (metin olarak) okur. Döner: (df, ayırıcı, 'sep=' satırı var mı)."""
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    had_sep = bool(lines) and lines[0].lower().startswith("sep=")
    if had_sep:
        lines = lines[1:]
    sep = ";" if lines[0].count(";") > lines[0].count(",") else ","
    return pd.read_csv(io.StringIO("\n".join(lines)), sep=sep, dtype=str, keep_default_na=False), sep, had_sep


class Store:
    """Noktaların kalıcı kaydı (JSON) ve manual_angles.csv senkronu. JSON esas kaynaktır."""

    def __init__(self):
        self.data = json.loads(SIDECAR.read_text(encoding="utf-8")) if SIDECAR.exists() else {}

    def entry(self, rnd, image):
        return self.data.get(str(rnd), {}).get(image)

    def is_done(self, rnd, image):
        e = self.entry(rnd, image)
        return bool(e and e.get("done"))

    def save_frame(self, rnd, image, state):
        self.data.setdefault(str(rnd), {})[image] = state.to_json()
        tmp = SIDECAR.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.data, indent=1), encoding="utf-8")
        os.replace(tmp, SIDECAR)
        return self.sync_csv()

    def sync_csv(self):
        """JSON'daki bitmiş karelerin açılarını CSV'ye yazar; diğer hücrelere dokunmaz. Başarılıysa True."""
        try:
            return self._sync_csv()
        except PermissionError:                           # CSV Excel'de açık
            return False

    def _sync_csv(self):
        df, sep, had_sep = read_raw_csv(CSV_PATH)
        for rnd, suffix in (("1", "manual"), ("2", "manual2")):
            entries = self.data.get(rnd, {})
            if not entries:
                continue
            for a in ANGLES:
                col = f"{a}_{suffix}_deg"
                if col not in df.columns:
                    df.insert(list(df.columns).index("elbow_manual_deg") + 1 + (ANGLES.index(a) if suffix == "manual2" else 0),
                              col, "")
            for image, e in entries.items():
                rows = df.index[df["image"] == image]
                if not e.get("done") or len(rows) == 0:
                    continue
                vals = FrameState.from_json(e).angles()
                for a in ANGLES:
                    txt = "" if np.isnan(vals[a]) else f"{vals[a]:.2f}"
                    df.loc[rows, f"{a}_{suffix}_deg"] = txt.replace(".", ",") if sep == ";" else txt
        tmp = CSV_PATH.with_suffix(".tmp")
        with open(tmp, "w", newline="", encoding="utf-8") as f:
            if had_sep:
                f.write(f"sep={sep}\n")
            df.to_csv(f, sep=sep, index=False)
        os.replace(tmp, CSV_PATH)
        return True


# ------------------------------------------------------------------ görünüm + olaylar
class Annotator:
    def __init__(self, frames, rnd, canvas, store):
        self.frames, self.rnd, self.store = frames, rnd, store
        self.W, self.H = canvas
        self.img = None
        self.state = FrameState()
        self.z = self.ox = self.oy = 0.0
        self.mouse = (self.W // 2, self.H // 2)
        self.pan0 = None
        self.msg = ""
        self.idx = 0

    # --- kare yükleme ve görünüm
    def load(self, idx):
        self.idx = idx
        _, _, image = self.frames[idx]
        self.img = cv2.imdecode(np.fromfile(str(IMG_DIR / image), np.uint8), cv2.IMREAD_COLOR)
        if self.img is None:
            raise IOError(f"Kare okunamadı: {IMG_DIR / image}")
        e = self.store.entry(self.rnd, image)           # yalnızca BU turun kaydı (1. tur 2. turda görünmez)
        self.state = FrameState.from_json(e) if e else FrameState()
        self.fit()
        self.msg = ""

    def fit(self):
        h, w = self.img.shape[:2]
        self.z_fit = min(self.W / w, self.H / h)
        self.z = self.z_fit
        self.ox = -(self.W / self.z - w) / 2
        self.oy = -(self.H / self.z - h) / 2

    def to_orig(self, x, y):
        """Pencere (görünüm) koordinatı -> orijinal görüntü koordinatı."""
        return x / self.z + self.ox, y / self.z + self.oy

    def to_view(self, X, Y):
        return (X - self.ox) * self.z, (Y - self.oy) * self.z

    def zoom(self, factor):
        mx, my = self.mouse
        X, Y = self.to_orig(mx, my)
        self.z = float(np.clip(self.z * factor, self.z_fit, MAX_ZOOM))
        self.ox, self.oy = X - mx / self.z, Y - my / self.z

    def pan(self, dx_view, dy_view):
        self.ox += dx_view / self.z
        self.oy += dy_view / self.z

    # --- fare
    def on_mouse(self, event, x, y, flags, _=None):
        y -= BAR_H                                       # üst bilgi çubuğunu çıkar
        self.mouse = (x, y)
        if event == cv2.EVENT_MOUSEWHEEL:                # tekerlek: imlecin altındaki nokta sabit kalarak zoom
            delta = (flags >> 16) & 0xFFFF                # tekerlek miktarı bayrağın üst 16 bitinde (işaretli)
            self.zoom(1.25 if delta and delta < 0x8000 else 1 / 1.25)
        elif event == cv2.EVENT_RBUTTONDOWN:
            self.pan0 = (x, y, self.ox, self.oy)
        elif event == cv2.EVENT_RBUTTONUP:
            self.pan0 = None
        elif event == cv2.EVENT_MOUSEMOVE and self.pan0 and flags & cv2.EVENT_FLAG_RBUTTON:
            x0, y0, ox0, oy0 = self.pan0
            self.ox, self.oy = ox0 - (x - x0) / self.z, oy0 - (y - y0) / self.z
        elif event == cv2.EVENT_LBUTTONDOWN and 0 <= y < self.H and isinstance(self.state.next_step(), tuple):
            X, Y = self.to_orig(x, y)
            h, w = self.img.shape[:2]
            if 0 <= X < w and 0 <= Y < h:
                self.state.click((X, Y))
                self.msg = ""

    # --- klavye; dönüş: None | 'next' | 'prev' | 'quit'
    def on_key(self, k):
        if k < 0:
            return None
        ch = chr(k) if k < 256 else ""
        st = self.state
        if st.next_step() == "facing":
            if k in LEFT or ch in ("a", "A"):
                st.set_facing(-1)
            elif k in RIGHT or ch in ("d", "D"):
                st.set_facing(+1)
        elif k in LEFT | RIGHT | UP | DOWN:
            step = 80                                    # ok yönünde görünümü kaydır
            self.pan(-step if k in LEFT else step if k in RIGHT else 0, -step if k in UP else step if k in DOWN else 0)
        if ch in ("+", "=", "z", "Z"):                   # z/x: Türkçe klavyede + için Shift gerekmesin
            self.zoom(1.25)
        elif ch in ("-", "_", "x", "X"):
            self.zoom(1 / 1.25)
        elif ch == "0":
            self.fit()
        elif ch in ("u", "U"):
            st.undo()
        elif ch in ("r", "R"):
            st.reset()
            self.msg = "Kare sifirlandi."
        elif ch in ("s", "S"):
            if not st.skip_group():
                self.msg = "Omuz/kalca zorunlu (kareyi bos gecmek icin 'n')."
        elif ch in ("n", "N"):
            st.reset()
            st.skip_all, st.facing = True, 0
            return self.commit()
        elif k == 13:                                    # Enter
            if st.next_step() is None:
                return self.commit()
            self.msg = "Kare henuz tamam degil."
        elif ch in ("b", "B"):
            return "prev" if self.idx > 0 else None
        elif ch in ("q", "Q") or k == 27:
            return "quit"
        return None

    def commit(self):
        ok = self.store.save_frame(self.rnd, self.frames[self.idx][2], self.state)
        if not ok:
            print("UYARI: manual_angles.csv yazilamadi (Excel'de acik olabilir). Veri annotation_points.json'da guvende; "
                  "CSV'yi kapatip bir sonraki karede otomatik guncellenecek.")
        return "next"

    # --- çizim
    def render(self):
        M = np.array([[self.z, 0, -self.z * self.ox], [0, self.z, -self.z * self.oy]], np.float32)
        view = cv2.warpAffine(self.img, M, (self.W, self.H), flags=cv2.INTER_LINEAR, borderValue=(45, 45, 45))
        pts = {p: tuple(int(round(c)) for c in self.to_view(*xy)) for p, xy in self.state.points.items()}
        for a, b in CHAINS:
            if a in pts and b in pts:
                cv2.line(view, pts[a], pts[b], (255, 255, 255), 1, cv2.LINE_AA)
        for g, parts in GROUPS.items():
            for p in parts:
                if p in pts:
                    cv2.circle(view, pts[p], 5, COLOR[g], -1, cv2.LINE_AA)
                    cv2.circle(view, pts[p], 5, (255, 255, 255), 1, cv2.LINE_AA)
                    cv2.putText(view, TAG[p], (pts[p][0] + 8, pts[p][1] - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2, cv2.LINE_AA)
                    cv2.putText(view, TAG[p], (pts[p][0] + 8, pts[p][1] - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 0), 1, cv2.LINE_AA)
        step = self.state.next_step()
        if step == "facing":
            prompt = "Kisi hangi yone bakiyor?   <-- SOL     SAG -->   (veya a / d)"
        elif isinstance(step, tuple):
            prompt = f"TIKLA: {PROMPT[step[1]]}" + ("" if step[0] == "trunk" else "   (s = bu grubu atla)")
        else:
            prompt = "Tamam.  ENTER = kaydet   u = geri al   r = bastan   n = kareyi bos gec"
        bar = np.full((BAR_H, self.W, 3), 30, np.uint8)
        _, _, image = self.frames[self.idx]
        done = sum(self.store.is_done(self.rnd, f[2]) for f in self.frames)
        lines = [(f"Tur {self.rnd} | kare {self.idx + 1}/{len(self.frames)} | bitmis {done} | {image} | zoom {self.z / self.z_fit:.1f}x", (200, 200, 200), 0.5),
                 (prompt, (255, 255, 255), 0.62),
                 (self.msg or "u geri | r bastan | s atla | tekerlek veya z/x zoom | oklar/sag-tus kaydir | b onceki | q cik", (150, 220, 255) if self.msg else (160, 160, 160), 0.45)]
        for i, (t, c, s) in enumerate(lines):
            cv2.putText(bar, t, (8, 24 + i * 30), cv2.FONT_HERSHEY_SIMPLEX, s, c, 1, cv2.LINE_AA)
        return np.vstack([bar, view])

    # --- pencere döngüsü
    def run(self, start):
        win = "manual_annotate"
        # WINDOW_NORMAL: pencere kenarından sürüklenerek büyütülüp küçültülebilir; OpenCV tıklamaları
        # yine çizilen görüntünün koordinatlarında verir, bu yüzden nokta dönüşümü değişmez
        cv2.namedWindow(win, cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO)
        cv2.resizeWindow(win, self.W, self.H + BAR_H)
        cv2.setMouseCallback(win, self.on_mouse)
        i = start
        while 0 <= i < len(self.frames):
            self.load(i)
            while True:
                cv2.imshow(win, self.render())
                k = cv2.waitKeyEx(30)
                if cv2.getWindowProperty(win, cv2.WND_PROP_VISIBLE) < 1:
                    return
                act = self.on_key(k)
                if act == "quit":
                    cv2.destroyAllWindows()
                    return
                if act in ("next", "prev"):
                    i += 1 if act == "next" else -1
                    break
        cv2.destroyAllWindows()
        print("Tum kareler bu turda bitti.")


def main(argv):
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", type=int, choices=(1, 2), default=1)
    ap.add_argument("--shuffle", action="store_true", help="kareleri sabit tohumla karıştır (2. tur için önerilir)")
    ap.add_argument("--start", type=int, default=None, help="bu sıradaki (1'den başlayan) kareden başla")
    ap.add_argument("--videos", nargs="*", default=None, help="yalnızca bu videoların kareleri (standing squat stoop)")
    ap.add_argument("--canvas", default="720x900", help="görüntü alanı GENxYÜK")
    ap.add_argument("--group", choices=("base", "extra", "pexels"), default="base",
                    help="base: temel doğrulama kareleri (varsayılan); extra: yüksek açılı ek kareler (validation_prep.py --extra); "
                         "pexels: ikinci kişi kalibrasyon testi (validation_prep.py --pexels)")
    args = ap.parse_args(argv)
    global IMG_DIR, CSV_PATH, SIDECAR
    if args.group != "base":     # her grup kendi klasörü, CSV'si ve JSON'u; diğer gruplara dokunulmaz
        g = args.group
        IMG_DIR, CSV_PATH, SIDECAR = VAL_DIR / g, VAL_DIR / f"manual_angles_{g}.csv", VAL_DIR / f"annotation_points_{g}.json"
    if not CSV_PATH.exists():
        print(f"{CSV_PATH.name} yok. Önce `python src/validation_prep.py{'' if args.group == 'base' else ' --' + args.group}` çalıştırılmalı.")
        return 1
    df, _, _ = read_raw_csv(CSV_PATH)                      # yalnızca video/kare/ad sütunları kullanılır
    frames = [(r.video, int(r.frame_idx), r.image) for r in df.itertuples()]
    if args.videos:
        frames = [f for f in frames if f[0] in args.videos]
    if args.shuffle:
        random.Random(2).shuffle(frames)
    store = Store()
    start = (args.start - 1) if args.start else next((i for i, f in enumerate(frames) if not store.is_done(args.round, f[2])), None)
    if start is None:
        print(f"Tur {args.round}: tüm kareler zaten bitmiş. Düzeltmek için --start N ile açıp 'b' ile gezin.")
        return 0
    W, H = (int(v) for v in args.canvas.lower().split("x"))
    print(f"Tur {args.round}: {len(frames)} kare, {start + 1}. kareden devam. Tuşlar için dosya başındaki açıklamaya bakın.")
    Annotator(frames, args.round, (W, H), store).run(start)
    done = sum(store.is_done(args.round, f[2]) for f in frames)
    print(f"Bitmiş kare: {done}/{len(frames)}. Kayıt: {SIDECAR}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
