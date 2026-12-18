"""
Açılış sayfası (yalnızca arayüz; HTML/CSS). app/app.py `render()` fonksiyonunu çağırır.

Yapı: 1 Hero (başlık, Başla düğmesi, stoop'un en riskli anı) · 2 Gözle değil, ölçerek · 3 Kanıt şeridi ·
4 Nasıl çalışır (uygulamanın kendi ekranlarından kesitler) · 5 Nerede işe yarar (şematik çizimler) · 6 Dürüst not.

Veri: app/assets/ altındaki hazır dosyalar (scripts/landing_assets.py üretir):
  hero_stoop.jpg/.json  stoop'un uygulamanın seçtiği en riskli anı; bel açısı ve REBA uygulamanın hesabıdır
  kanit.json            üç kanıt sayısı (outputs/ dosyalarından hesaplanmış)
  adim_2..4.jpg         ekran kesitleri (adım 1 çizimdir)
Renkler: madde puanı sistemi (yeşil→kırmızı) yalnızca veriyi gösterir (etiket noktaları, çizim figürleri);
vurgu rengi tek: mavi. Teknik terim kullanılmaz.
"""
import base64
import json
from functools import lru_cache
from html import escape
from pathlib import Path

import streamlit as st

ASSETS = Path(__file__).resolve().parent / "assets"
BLUE = "#2563c9"
INK = "#0f1b2d"

CSS = """
<style>
.lp-hero-l {padding-top: .6rem;}
.lp-eyebrow {font-size: .95rem; font-weight: 700; letter-spacing: .09em; text-transform: uppercase; color: #2563c9; margin-bottom: .9rem;}
.lp-h1 {font-size: clamp(2.3rem, 4.6vw, 3.9rem); font-weight: 800; line-height: 1.07; color: #0f1b2d; letter-spacing: -.02em;}
.lp-sub {font-size: clamp(1.1rem, 1.6vw, 1.4rem); line-height: 1.4; color: #3c4148; margin: 1.1rem 0 1.6rem 0; max-width: 34rem;}
.st-key-basla button {min-height: 4.3rem; padding: 0 3.4rem; border-radius: 14px; box-shadow: 0 6px 18px rgba(37,99,201,.28);}
.st-key-basla button p {font-size: 1.5rem !important; font-weight: 700;}
.lp-hero-r {display: flex; justify-content: center;}
.lp-fig {width: min(100%, 30rem); margin: 0; background: #f4f6f9; border-radius: 22px; overflow: hidden;
          box-shadow: 0 2px 4px rgba(15,27,45,.06), 0 18px 44px rgba(15,27,45,.12);}
.lp-art {padding: 1.6rem 2rem .4rem 2rem;}
.lp-art svg {display: block; width: 100%; height: auto; max-height: 400px;}
.lp-tag-k {font-size: .8rem; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: #2563c9; margin-bottom: .2rem;}
.lp-tag {margin: .4rem 1rem 1rem 1rem; background: #fff; border-radius: 14px; padding: .7rem 1rem;
         box-shadow: 0 1px 2px rgba(15,27,45,.06);}
.lp-tag-r {font-size: 1.1rem; font-weight: 700; color: #0f1b2d; line-height: 1.5;}
.lp-tag-r i {display: inline-block; width: .8rem; height: .8rem; border-radius: 50%; margin-right: .4rem; vertical-align: -.05rem;}
.lp-tag-r span {white-space: nowrap; margin-right: .5rem;}
.lp-tag-s {font-size: .85rem; color: #5b626b; margin-top: .1rem;}
.lp-sec {margin-top: 3.8rem;}
.lp-h2 {font-size: clamp(1.6rem, 2.6vw, 2.3rem); font-weight: 800; color: #0f1b2d; letter-spacing: -.01em; margin-bottom: 1.1rem;}
.lp-card {background: #fff; border: 1px solid #e6e9ee; border-radius: 18px; padding: 1.2rem 1.4rem;
          box-shadow: 0 1px 2px rgba(15,27,45,.05), 0 8px 24px rgba(15,27,45,.06);}
.lp-cmp {display: grid; grid-template-columns: 1fr 1fr; gap: 1.3rem;}
.lp-ct {font-size: 1.35rem; font-weight: 800; margin-bottom: .7rem; color: #0f1b2d;}
.lp-muted .lp-ct {color: #5b626b;}
.lp-accent {border-color: #2563c9; background: #f4f8ff;}
.lp-accent .lp-ct {color: #0b3d91;}
.lp-li {display: flex; align-items: center; gap: .7rem; font-size: 1.2rem; padding: .35rem 0; color: #1f2328;}
.lp-muted .lp-li {color: #4a5058;}
.lp-li svg {flex: none; width: 1.5rem; height: 1.5rem;}
.lp-ev {display: grid; grid-template-columns: repeat(3, 1fr); gap: 1.3rem;}
.lp-num {font-size: clamp(2.8rem, 5vw, 4.2rem); font-weight: 800; line-height: 1; color: #2563c9; letter-spacing: -.02em;}
.lp-lab {font-size: 1.15rem; line-height: 1.35; color: #1f2328; margin-top: .7rem;}
.lp-lab small {display: block; font-size: .95rem; color: #5b626b; margin-top: .25rem;}
.lp-src {font-size: .9rem; color: #6b7178; margin-top: .8rem; padding-top: .6rem; border-top: 1px solid #eef0f3;}
.lp-steps {display: grid; grid-template-columns: repeat(4, 1fr); gap: 1.3rem;}
.lp-step {padding: .7rem .7rem 1.1rem .7rem;}
.lp-shot {aspect-ratio: 2 / 1; overflow: hidden; border-radius: 12px; border: 1px solid #e6e9ee; background: #fff;}
.lp-shot img {width: 100%; height: 100%; object-fit: cover; object-position: top left; display: block;}
.lp-shot svg {width: 100%; height: 100%; display: block; background: #f4f6f9;}
.lp-sb {display: flex; gap: .7rem; align-items: flex-start; margin: .9rem .5rem .2rem .5rem;}
.lp-badge {flex: none; width: 1.9rem; height: 1.9rem; border-radius: 50%; background: #2563c9; color: #fff; font-weight: 800;
           text-align: center; line-height: 1.9rem; font-size: 1.05rem;}
.lp-st {font-size: 1.15rem; font-weight: 700; line-height: 1.3; color: #0f1b2d;}
.lp-sc {font-size: .9rem; color: #6b7178; margin: .35rem .5rem 0 3.1rem;}
.lp-use {display: grid; grid-template-columns: repeat(4, 1fr); gap: 1.3rem;}
.lp-use .lp-card {padding: 1rem 1.2rem 1.3rem 1.2rem;}
.lp-draw {background: #f4f6f9; border-radius: 14px; padding: .4rem 0;}
.lp-draw svg {display: block; width: 100%; height: auto; max-height: 250px;}
.lp-ut {font-size: 1.25rem; font-weight: 800; margin: .9rem 0 .3rem 0; color: #0f1b2d;}
.lp-ud {font-size: 1.05rem; line-height: 1.4; color: #3c4148;}
.lp-fn {font-size: .9rem; color: #6b7178; margin-top: .8rem;}
.lp-honest {display: flex; gap: .9rem; align-items: flex-start; margin: 3.4rem 0 1rem 0; padding: 1rem 1.3rem; background: #f4f6f9;
            border-radius: 14px; font-size: 1.02rem; line-height: 1.5; color: #3c4148;}
.lp-honest svg {flex: none; width: 1.6rem; height: 1.6rem; margin-top: .1rem;}
.lp-honest b {color: #0f1b2d;}
@media (max-width: 1100px) {
  .lp-steps, .lp-use {grid-template-columns: repeat(2, 1fr);}
  .lp-ev {grid-template-columns: 1fr;}
}
@media (max-width: 700px) {
  .lp-cmp, .lp-steps, .lp-use {grid-template-columns: 1fr;}
  .lp-sec {margin-top: 2.8rem;}
  .lp-tag-r span {white-space: normal;}
}
</style>
"""


def tr(x, d=1):
    return f"{x:.{d}f}".replace(".", ",")


@lru_cache(maxsize=None)
def _b64(name):
    return base64.b64encode((ASSETS / name).read_bytes()).decode()


def _json(name):
    return json.loads((ASSETS / name).read_text(encoding="utf-8"))


def _check(color):
    return (f'<svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="9.5" fill="{color}"/>'
            '<path d="M5.5 10.4l3 3 6-6.6" stroke="#fff" stroke-width="2" fill="none" stroke-linecap="round" '
            'stroke-linejoin="round"/></svg>')


def _dash():
    return ('<svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="9.5" fill="#d3d8df"/>'
            '<path d="M6 10h8" stroke="#fff" stroke-width="2" stroke-linecap="round"/></svg>')


# ---------------------------------------------------------------- şematik çöp adamlar (elle tanımlanmış koordinatlar)
ARM, LEG, NEUTRAL = "#2a78d6", "#1baf7a", "#aab0b8"      # uygulamanın iskelet çizimiyle aynı renkler


def _stick(levels, j, trunk_lvl=None, arm_lvl=None, props=""):
    """Yandan görünüşlü şematik figür. j: sh, el, wr, hip, kn, an (x, y); baş, gövdenin uzantısına çizilir. Gövde ve kol, ilgili madde puanının
    renginde (levels[1..4]); verilmezse uygulamadaki sabit renkler. ÖLÇÜM DEĞİL, çizimdir."""
    def line(a, b, col, w=7):
        return (f'<line x1="{j[a][0]}" y1="{j[a][1]}" x2="{j[b][0]}" y2="{j[b][1]}" stroke="{col}" stroke-width="{w}" '
                'stroke-linecap="round"/>')
    t_col = levels[trunk_lvl][1] if trunk_lvl else "#eb783c"
    a_col = levels[arm_lvl][1] if arm_lvl else ARM
    segs = (line("hip", "kn", LEG, 6) + line("kn", "an", LEG, 6) + line("sh", "el", a_col, 6) + line("el", "wr", a_col, 6)
            + line("hip", "sh", t_col, 9))
    dots = "".join(f'<circle cx="{p[0]}" cy="{p[1]}" r="3.6" fill="#fff" stroke="#282828" stroke-width=".9"/>'
                   for p in j.values())
    (sx, sy), (hx_, hy_) = j["sh"], j["hip"]
    n = max(1.0, ((sx - hx_) ** 2 + (sy - hy_) ** 2) ** 0.5)
    hx, hy = sx + 15 * (sx - hx_) / n, sy + 15 * (sy - hy_) / n
    head = f'<circle cx="{hx:.1f}" cy="{hy:.1f}" r="8.5" fill="#e3e7ec" stroke="{NEUTRAL}" stroke-width="1.5"/>'
    foot = (f'<line x1="{j["an"][0]}" y1="{j["an"][1]}" x2="{j["an"][0] + 13}" y2="{j["an"][1]}" stroke="{LEG}" '
            'stroke-width="5" stroke-linecap="round"/>')
    floor = '<line x1="8" y1="137" x2="152" y2="137" stroke="#cfd4db" stroke-width="2" stroke-linecap="round"/>'
    return (f'<svg viewBox="14 0 142 144" role="img" aria-label="Şematik çizim" xmlns="http://www.w3.org/2000/svg">'
            f'{floor}{props}{head}{foot}{segs}{dots}</svg>')


def film_svg():
    """Adım 1 çizimi: telefon tripodda, kişiyi yandan ve tam boy çekiyor (şematik; ayrıntı uygulamanın iskelet renkleriyle)."""
    g = "#cfd4db"
    dot = lambda x, y: f'<circle cx="{x}" cy="{y}" r="4.2" fill="#fff" stroke="#282828" stroke-width="1"/>'
    ln = lambda a, b, c, w: f'<line x1="{a[0]}" y1="{a[1]}" x2="{b[0]}" y2="{b[1]}" stroke="{c}" stroke-width="{w}" stroke-linecap="round"/>'
    an_, kn, hip, sh, el, wr = (270, 176), (272, 142), (270, 108), (272, 62), (276, 88), (279, 112)
    body = (ln(hip, kn, LEG, 7) + ln(kn, an_, LEG, 7) + ln(sh, el, ARM, 7) + ln(el, wr, ARM, 7) + ln(hip, sh, "#eb783c", 10)
            + ln(an_, (284, 176), LEG, 6) + "".join(dot(*q) for q in (an_, kn, hip, sh, el, wr)))
    return ('<svg viewBox="0 0 400 200" role="img" aria-label="Telefon tripodda, kişiyi yandan ve tam boy çekiyor" '
            'xmlns="http://www.w3.org/2000/svg">'
            f'<line x1="12" y1="180" x2="388" y2="180" stroke="{g}" stroke-width="3" stroke-linecap="round"/>'
            '<polygon points="84,104 214,24 214,184" fill="#2563c9" opacity=".10"/>'
            '<rect x="218" y="22" width="106" height="160" rx="8" fill="none" stroke="#2563c9" stroke-width="2.5" stroke-dasharray="7 6"/>'
            f'{ln((70, 136), (52, 180), g, 4)}{ln((70, 136), (88, 180), g, 4)}{ln((70, 136), (70, 180), g, 4)}'
            '<rect x="56" y="82" width="28" height="54" rx="6" fill="#0f1b2d"/><rect x="60" y="88" width="20" height="38" rx="2" fill="#2563c9" opacity=".35"/>'
            '<circle cx="70" cy="85" r="1.8" fill="#9aa3ad"/>'
            f'<circle cx="274" cy="47" r="12" fill="#e3e7ec" stroke="{NEUTRAL}" stroke-width="1.5"/>{body}</svg>')


def figures(levels):
    prop = "#cfd4db"
    lift = _stick(levels, dict(sh=(104, 94), el=(107, 111), wr=(110, 125), hip=(54, 78), kn=(57, 108), an=(58, 136)),
                  trunk_lvl=4, props=f'<rect x="100" y="124" width="30" height="13" rx="2" fill="{prop}"/>')
    squat = _stick(levels, dict(sh=(66, 58), el=(88, 74), wr=(108, 90), hip=(44, 100), kn=(82, 104), an=(78, 136)),
                   trunk_lvl=3,
                   props=f'<path d="M118 137 q2 -10 5 -2 q2 -12 6 -1 q2 -8 5 0" stroke="{prop}" stroke-width="3" fill="none" stroke-linecap="round"/>')
    bench = _stick(levels, dict(sh=(71, 42), el=(92, 56), wr=(110, 60), hip=(59, 79), kn=(62, 108), an=(61, 136)),
                   trunk_lvl=2,
                   props=(f'<rect x="102" y="62" width="50" height="6" rx="2" fill="{prop}"/>'
                          f'<line x1="108" y1="68" x2="108" y2="137" stroke="{prop}" stroke-width="4"/>'
                          f'<line x1="146" y1="68" x2="146" y2="137" stroke="{prop}" stroke-width="4"/>'))
    shelf = _stick(levels, dict(sh=(60, 46), el=(80, 30), wr=(100, 17), hip=(58, 82), kn=(60, 110), an=(60, 136)),
                   trunk_lvl=1, arm_lvl=4,
                   props=(f'<rect x="96" y="20" width="56" height="4" rx="2" fill="{prop}"/>'
                          f'<rect x="112" y="8" width="15" height="12" rx="2" fill="{prop}"/>'
                          f'<rect x="132" y="11" width="14" height="9" rx="2" fill="{prop}"/>'
                          f'<rect x="96" y="92" width="56" height="4" rx="2" fill="{prop}"/>'
                          f'<line x1="150" y1="24" x2="150" y2="137" stroke="{prop}" stroke-width="4"/>'))
    return lift, squat, bench, shelf


# ---------------------------------------------------------------- parçalar
def hero_left():
    return ('<div class="lp-hero-l"><div class="lp-eyebrow">Ergonomik Risk Analizi</div>'
            '<div class="lp-h1" role="heading" aria-level="1">Bir telefon videosundan çalışanın duruş riskini ölçün</div>'
            '<div class="lp-sub">Yarı otomatik bir araç: duruşu ölçer, REBA riskini ve işin standart süresini hesaplar.</div></div>')


def hero_right(levels):
    h = _json("hero_stoop.json")
    bel_col, reba_col = levels[h["bel_puan"]][1], levels[h["reba_seviye"]][1]
    return ('<div class="lp-hero-r"><figure class="lp-fig"><div class="lp-art">'
            f'{figures(levels)[0].replace("14 0 142 144", "12 66 146 76")}</div>'
            '<figcaption class="lp-tag"><div class="lp-tag-k">Örnek çıktı</div><div class="lp-tag-r">'
            f'<span><i style="background:{bel_col}"></i>Bel eğimi {h["bel_deg"]}°</span>·'
            f'<span style="margin-left:.5rem"><i style="background:{reba_col}"></i>REBA {h["reba"]} — {escape(h["risk"])}</span>'
            '</div><div class="lp-tag-s">Senaryo: 5–10 kg koli, sık tekrar. Yük ve tekrar kullanıcı girdisidir. Çizim şematiktir.</div>'
            '</figcaption></figure></div>')


def sections(levels):
    k = _json("kanit.json")
    lift, squat, bench, shelf = figures(levels)
    steps = [("Telefonla yandan çek", "Video seç"), ("Program eklem noktalarını bulur", "Duruşa bak"),
             ("Riskli anları seçer, sen onaylar ve eksik bilgileri girersin", "Risk puanı"),
             ("REBA puanı ve standart süre", "İş süresi")]
    def shot(i, scr):
        if i == 1:
            return film_svg()
        return f'<img src="data:image/jpeg;base64,{_b64(f"adim_{i}.jpg")}" alt="Uygulamada “{escape(scr)}” ekranı">'

    step_html = "".join(
        f'<div class="lp-card lp-step"><div class="lp-shot">{shot(i, scr)}</div>'
        f'<div class="lp-sb"><span class="lp-badge">{i}</span><div class="lp-st">{escape(t)}</div></div>'
        f'<div class="lp-sc">Uygulamada: {escape(scr)}</div></div>'
        for i, (t, scr) in enumerate(steps, 1))
    uses = [(lift, "Depo / kargo", "Yerden koli kaldırırken belin ne kadar eğildiğini gösterir."),
            (squat, "Tarım", "Eğilerek ve çömelerek yapılan hasatta en zorlayıcı anları bulmaya yardım eder."),
            (bench, "Montaj hattı", "Uzun süre öne eğik çalışmada zamanın ne kadarının eğik geçtiğini gösterir."),
            (shelf, "Market / raf düzenleme", "Alçak ve yüksek raflara uzanırken belin ve kolun duruşunu gösterir.")]
    use_html = "".join(f'<div class="lp-card"><div class="lp-draw">{svg}</div><div class="lp-ut">{escape(t)}</div>'
                       f'<div class="lp-ud">{escape(d)}</div></div>' for svg, t, d in uses)
    info = ('<svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="10" cy="10" r="9.5" fill="none" stroke="#6b7178"/>'
            '<path d="M10 9v5" stroke="#6b7178" stroke-width="1.8" stroke-linecap="round"/>'
            '<circle cx="10" cy="6" r="1.1" fill="#6b7178"/></svg>')
    return (
        '<div class="lp-sec"><div class="lp-h2" role="heading" aria-level="2">Gözle değil, ölçerek</div><div class="lp-cmp">'
        '<div class="lp-card lp-muted"><div class="lp-ct">Elle değerlendirme</div>'
        f'<div class="lp-li">{_dash()}Açılar gözle tahmin edilir</div><div class="lp-li">{_dash()}Yalnızca tek bir an incelenir</div>'
        f'<div class="lp-li">{_dash()}Sonuç kişiden kişiye değişir</div></div>'
        '<div class="lp-card lp-accent"><div class="lp-ct">Bu araç</div>'
        f'<div class="lp-li">{_check(BLUE)}Açı ölçülür</div><div class="lp-li">{_check(BLUE)}Tüm kareler taranır</div>'
        f'<div class="lp-li">{_check(BLUE)}Süre hesaplanır</div></div></div></div>'

        '<div class="lp-sec"><div class="lp-h2" role="heading" aria-level="2">Ön testin sonuçları</div><div class="lp-ev">'
        f'<div class="lp-card"><div class="lp-num">{tr(k["ortalama_fark_deg"])}°</div>'
        f'<div class="lp-lab">Gövde açısında elle ölçümle ortalama fark<small>{k["dogrulama_kare"]} kare</small></div>'
        '<div class="lp-src">Kaynak: ön rapor, Bölüm 4.2</div></div>'
        f'<div class="lp-card"><div class="lp-num">{tr(k["ayrisma_deg"])}°</div>'
        '<div class="lp-lab">Çömelme ile belden eğilme arasındaki gövde eğimi farkı<small>Program ikisini açıkça ayırt etti</small></div>'
        '<div class="lp-src">Kaynak: ön rapor, Bölüm 4.1</div></div>'
        f'<div class="lp-card"><div class="lp-num">{k["kosul_sayisi"]}</div>'
        '<div class="lp-lab">zor görüntü koşulunda test edildi<small>Sis, yağmur, karanlık, bulanıklık, gürültü, engel</small></div>'
        '<div class="lp-src">Kaynak: ön rapor, Bölüm 3.7 ve 4.5</div></div></div></div>'

        f'<div class="lp-sec"><div class="lp-h2" role="heading" aria-level="2">Nasıl çalışır?</div><div class="lp-steps">{step_html}</div></div>'

        '<div class="lp-sec"><div class="lp-h2" role="heading" aria-level="2">Nerede işe yarar?</div>'
        f'<div class="lp-use">{use_html}</div>'
        '<div class="lp-fn">Çizimler şematiktir; ölçüm değildir. Renkler uygulamadaki madde puanı renkleridir.</div></div>'

        f'<div class="lp-honest">{info}<div><b>Dürüst not.</b> Diz ve bilek tek kameradan güvenilir ölçülemiyor, program bazen '
        'emin görünürken yanılabiliyor; bu yüzden kritik anlarda karar kullanıcıda. Kişi tam yandan ve tam boy çekilmeli, '
        'videoda tek kişi olmalı. Sonuçlar tek kişide ve tek çekim ortamında ölçüldü. Uzman değerlendirmesinin yerini almaz; '
        'ön tarama aracıdır.</div></div>')


def render(levels, on_start):
    """levels: app.py LEVELS ({1..4: (ad, arka plan, yazı)}). on_start: "Başla" düğmesinin çağıracağı fonksiyon."""
    st.markdown(CSS, unsafe_allow_html=True)
    left, right = st.columns([1.05, 1], gap="large", vertical_alignment="center")
    with left:
        st.markdown(hero_left(), unsafe_allow_html=True)
        st.button("Başla  →", key="basla", type="primary", width="content", on_click=on_start)
    right.markdown(hero_right(levels), unsafe_allow_html=True)
    st.markdown(sections(levels), unsafe_allow_html=True)
