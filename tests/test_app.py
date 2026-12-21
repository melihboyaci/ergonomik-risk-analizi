"""Streamlit uygulamasının duman testleri (sade arayüz): uygulama açılış sayfasıyla açılmalı, her adım squat ve stoop ile hatasız açılmalı, arayüzde
teknik terim geçmemeli, ana sonuçlar ekranda görünmeli. Videolar (videos/) yoksa atlanır."""
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / "app" / "app.py"
VIDEOS = ROOT / "videos"

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

FORBIDDEN = ["kalibre", "ofset", "bant", "visibility"]


def _run(video, step, **extra):
    if not (VIDEOS / video).exists():
        pytest.skip(f"{video} yok")
    at = AppTest.from_file(str(APP), default_timeout=300)
    at.query_params["video"] = video
    at.query_params["adim"] = step
    for k, v in extra.items():
        at.query_params[k] = v
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def _strings(msg):
    """Bir protobuf mesajındaki tüm metin DEĞERLERİ (alan adları değil): etiket, ipucu, seçenek, gövde..."""
    out = []
    for field, val in msg.ListFields():
        vals = val if isinstance(val, (list, tuple)) or type(val).__name__.startswith("Repeated") else [val]
        for v in vals:
            if isinstance(v, str):
                out.append(v)
            elif hasattr(v, "ListFields"):
                out += _strings(v)
    return out


def _texts(node):
    out = []
    proto = getattr(node, "proto", None)
    if proto is not None:
        out += _strings(proto)
    for ch in getattr(node, "children", {}).values():
        out += _texts(ch)
    return out


def _md(at):
    return "\n".join(m.value for m in at.markdown)


@pytest.mark.parametrize("video", ["squat.mp4", "stoop.mp4"])
@pytest.mark.parametrize("step", ["video", "durus", "risk", "sure", "zor"])
def test_steps_open_without_jargon(video, step):
    at = _run(video, step)
    text = "\n".join(_texts(at.main) + _texts(at.sidebar)).lower()
    for w in FORBIDDEN:
        assert w not in text, f"'{w}' arayüzde geçiyor ({step})"
    assert "Bu ekranda:" in _md(at)                     # her ekranda tek cümlelik açıklama


def test_default_calibration_makes_upright_frame_upright():
    """Varsayılan 'en sakin dik bölüm': squat'ta dik duran kare (460) bel kartında ~0° görünmeli (eskiden −19°)."""
    at = _run("squat.mp4", "durus", kare="230")
    vals = [int(v) for v in re.findall(r'<div class="v">(-?\d+)°</div>', _md(at))]
    assert vals and abs(vals[0]) <= 2, vals


def test_durus_summary_sentence():
    at = _run("squat.mp4", "durus")
    assert re.search(r"zamanının <b>%\d+</b> kadarını belini", _md(at))


def test_risk_card_shows_reba_out_of_15():
    at = _run("squat.mp4", "risk")
    assert re.search(r"REBA \d+ / 15", _md(at))


def test_risk_asks_unmeasured_knee():
    """Stoop'ta en riskli anda ayak bileği güvenilmez: program diz önermez, puan için yanıt ister."""
    at = _run("stoop.mp4", "risk")
    at.session_state["w_secili"] = 101              # yayın dalı (30 fps): ilk aday (484) ölçülebilir; 101'de ayak bileği güvenilmez
    at.run()
    assert "sorusunu yanıtlayın" in _md(at)
    assert any("diz ölçülemedi" in c.value for c in at.caption)


def test_sure_finds_four_repetitions():
    at = _run("squat.mp4", "sure")
    md = _md(at)
    assert "<b>4 tekrar</b>" in md and "<b>3 tam çevrim</b> ortalamaya alındı" in md
    assert "eksik çevrim" in md                                         # son tekrar zaman şeridinde işaretli
    assert re.search(r"ölçülen süresi <b>\d+,\d s</b> → standart süre <b>\d+,\d s</b>", md)
    assert re.search(r"belin eğik geçen süresi <b>\d+,\d s</b>", md)      # ikinci değer ayrı etiketli


def test_sure_save_band_table_covers_whole_video_and_header_states_basis():
    import pandas as pd
    out = ROOT / "outputs" / "final" / "uygulama"
    before = set(out.glob("*")) if out.exists() else set()
    at = _run("squat.mp4", "sure")
    save = next(b for b in at.button if b.label == "Sonucu kaydet")
    save.click().run(timeout=120)
    new = set(out.glob("*")) - before
    try:
        files = [f for f in new if f.name.endswith("_bantlar.csv")]
        assert files, "bant tablosu kaydedilmedi"
        df = pd.read_csv(files[0], encoding="utf-8-sig")
    finally:
        for f in new:
            f.unlink()
    cols = [c for c in df.columns if c.startswith("sure_s")]
    assert cols and "Videonun tamamı," in cols[0]                         # başlık hangi sürenin baz alındığını söyler
    trunk = df[df["aci"] == "Gövde"]
    assert trunk["kare"].sum() > 700                                      # videonun tamamı (810 kare, 30 fps), yalnızca çevrim içi değil


def test_zor_silent_error_with_heavy_occlusion():
    """Yayın dalı videolarında (yüzü bulanık, 720p/30 fps) çok yağmur/sis/gürültü kişiyi tamamen kaybettirir; sessiz hata
    bu videoda çok büyük engelle (kare 84) görülür. Özgün videodaki yağmur bulgusu outputs/final/sessiz_hata.json'dadır."""
    at = _run("squat.mp4", "zor", kare="84", engel="Çok")
    assert "sessiz hata" in _md(at)


def test_zor_clean_image_is_correct():
    at = _run("squat.mp4", "zor", kare="84")
    assert "Program hâlâ doğru görüyor" in _md(at)


def test_cards_show_item_score_not_risk_words():
    """Bel/kol/diz kartları madde puanını gösterir ("puan X/4"); risk kelimeleri yalnızca REBA sonuç kartında."""
    at = _run("stoop.mp4", "durus", kare="484")
    md = _md(at)
    assert "puan 4/4" in md and "Çok eğik" in md and "Çok açık" in md
    for w in ("Düşük", "Yüksek", "Çok yüksek", ">Orta<"):
        assert w not in md, w


def test_risk_suggests_arm_hanging_on_stoop():
    at = _run("stoop.mp4", "risk")
    boxes = [c for c in at.checkbox if "kol sarkıyor" in c.label]
    assert boxes and boxes[0].value is True and "program önerisi" in boxes[0].label


# ---------------------------------------------------------------- açılış sayfası (video gerektirmez)
ASSETS = ROOT / "app" / "assets"


def _landing(**params):
    at = AppTest.from_file(str(APP), default_timeout=300)
    for k, v in params.items():
        at.query_params[k] = v
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def _landing_html(at):
    return "\n".join(m.value for m in at.markdown)


def _landing_text(at):
    """Açılış sayfasında okunan metin: stil bloğu, gömülü görseller ve etiketler çıkarılmış; düğme etiketleri eklenmiş."""
    html = re.sub(r"<style>.*?</style>", "", _landing_html(at), flags=re.S)
    visible = re.sub(r"<[^>]+>", " ", html)
    return "\n".join([visible] + [b.label for b in at.button])


@pytest.mark.parametrize("params", [{}, {"adim": "giris"}, {"adim": "yok-boyle-bir-adim"}])
def test_app_opens_on_landing_page(params):
    at = _landing(**params)
    assert [b.label for b in at.button] == ["Başla  →"]
    assert not at.get("button_group")                   # adım göstergesi açılışta yok
    assert "Ergonomik Risk Analizi" in _landing_text(at)


def test_landing_sections_in_order():
    text = _landing_text(_landing())
    parts = ["Ergonomik Risk Analizi", "Bir telefon videosundan çalışanın duruş riskini ölçün",
             "Bel eğimi", "REBA", "Gözle değil, ölçerek", "Elle değerlendirme", "Bu araç", "Ön testin sonuçları",
             "Nasıl çalışır?", "Telefonla yandan çek", "Program eklem noktalarını bulur", "Riskli anları seçer",
             "REBA puanı ve standart süre", "Nerede işe yarar?", "Depo / kargo", "Tarım", "Montaj hattı",
             "Market / raf düzenleme", "Dürüst not", "ön tarama aracıdır"]
    pos = 0
    for part in parts:
        i = text.find(part, pos)
        assert i >= 0, f"'{part}' yok ya da sırası yanlış"
        pos = i + len(part)


def test_landing_without_jargon():
    at = _landing()
    text = "\n".join(_texts(at.main) + _texts(at.sidebar))
    text = re.sub(r"<style>.*?</style>", "", text, flags=re.S)
    text = re.sub(r"data:image/jpeg;base64,[A-Za-z0-9+/=]+", "", text).lower()
    for w in FORBIDDEN:
        assert w not in text, f"'{w}' açılış sayfasında geçiyor"


def test_landing_has_no_emoji():
    text = _landing_html(_landing())
    text = re.sub(r"data:image/jpeg;base64,[A-Za-z0-9+/=]+", "", text)
    assert not re.search("[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B50\u2B06\uFE0F]", text)


def test_landing_numbers_are_only_the_known_ones():
    """Sayfadaki tüm sayılar bilinen kaynaklardan gelir: hero etiketi (hero_stoop.json), kanıt şeridi (kanit.json),
    kaynak bölüm numaraları ve adım rozetleri. Başka sayı (ör. uydurma yüzde) geçmemeli."""
    import json
    h = json.loads((ASSETS / "hero_stoop.json").read_text(encoding="utf-8"))
    k = json.loads((ASSETS / "kanit.json").read_text(encoding="utf-8"))
    tr = lambda x: f"{x:.1f}".replace(".", ",")
    allowed = {str(h["bel_deg"]), str(h["reba"]), tr(k["ortalama_fark_deg"]), tr(k["ayrisma_deg"]), str(k["kosul_sayisi"]),
               str(k["dogrulama_kare"]), "1", "2", "3", "4", "4.2", "4.1", "3.7", "4.5", "5", "10"}   # "5–10 kg koli" senaryo yazısı
    found = set(re.findall(r"\d+(?:[.,]\d+)?", _landing_text(_landing())))
    assert found <= allowed, sorted(found - allowed)
    text = _landing_text(_landing())
    assert not re.search(r"%|\byüzde\b", text, re.I)
    for src in ("Bölüm 4.2", "Bölüm 4.1", "Bölüm 3.7 ve 4.5"):    # her kanıt sayısının kaynağı yazılı
        assert src in text


def test_landing_evidence_strip_shows_numbers_from_kanit_json():
    import json
    k = json.loads((ASSETS / "kanit.json").read_text(encoding="utf-8"))
    text = _landing_text(_landing())
    assert f"{k['ortalama_fark_deg']:.1f}".replace(".", ",") + "°" in text
    assert f"{k['ayrisma_deg']:.1f}".replace(".", ",") + "°" in text
    assert f"{k['dogrulama_kare']} kare" in text and f"{k['kosul_sayisi']}" in text


def test_landing_has_four_steps_and_four_use_cards():
    html = _landing_html(_landing())
    assert html.count('class="lp-card lp-step"') == 4
    assert html.count('class="lp-draw"') == 4
    assert "Şematik" in html or "şematik" in html           # çizimlerin ölçüm olmadığı belirtilmiş
    assert html.count("<svg") >= 4 + 3


def test_landing_uses_app_level_colors():
    """Hero etiketindeki renk noktaları app.py LEVELS renkleridir (tek renk sistemi)."""
    import json
    h = json.loads((ASSETS / "hero_stoop.json").read_text(encoding="utf-8"))
    src = APP.read_text(encoding="utf-8")
    levels = dict(re.findall(r'(\d): \("[^"]+", "(#[0-9a-fA-F]{6})"', src))
    html = _landing_html(_landing())
    assert f'background:{levels[str(h["bel_puan"])]}' in html
    assert f'background:{levels[str(h["reba_seviye"])]}' in html


def test_hero_caption_states_scenario_is_user_input():
    text = _landing_text(_landing())
    assert "Senaryo: 5–10 kg koli, sık tekrar. Yük ve tekrar kullanıcı girdisidir." in re.sub(r"\s+", " ", text)


def test_start_button_opens_step_one():
    at = _landing()
    at.button(key="basla").click().run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state["adim"] == "video"
    assert "Analiz edilecek videoyu seçin" in _md(at)


def test_hero_values_match_what_the_app_computes():
    """Hero etiketi elle yazılmadı: stoop'un ilk adayında senaryo (b) girdileriyle (5–10 kg, tutuş orta, sık tekrar, dizler
    düz, kol sarkıyor önerisi açık) uygulamanın bel kartı ve REBA kartıyla aynı olmalı."""
    import json
    if not (VIDEOS / "stoop.mp4").exists():
        pytest.skip("stoop.mp4 yok")
    h = json.loads((ASSETS / "hero_stoop.json").read_text(encoding="utf-8"))
    assert h["video"] == "stoop.mp4"
    at = AppTest.from_file(str(APP), default_timeout=300)
    at.query_params["video"], at.query_params["adim"] = "stoop.mp4", "risk"
    at.session_state[f"w_q_diz_{h['kare']}"] = 0          # dizler düz
    at.session_state["w_q_yuk"] = 1                       # yük 5–10 kg
    at.session_state["w_q_tutus"] = 1                     # tutuş orta
    at.session_state["w_q_tekrar"] = True                 # sık tekrar
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.session_state["w_secili"] == h["kare"]     # uygulamanın seçtiği ilk aday, hero karesiyle aynı
    md = _md(at)
    assert f"REBA {h['reba']} / 15" in md and f"{h['risk']} risk" in md
    at2 = _run("stoop.mp4", "durus", kare=str(h["kare"]))
    assert f"{h['bel_deg']}°" in _md(at2)


def test_deploy_upload_only_on_video_step_and_cache_ships_with_repo():
    """Yayın dalı: yükleyici yalnızca "Video seç" adımında; hazır videoların poz önbelleği depoyla gelir ve video yolu göreli."""
    import json
    at = _run("squat.mp4", "video")
    assert len(at.get("file_uploader")) == 1
    assert len(_run("squat.mp4", "durus").get("file_uploader")) == 0
    metas = [json.loads(p.read_text(encoding="utf-8")) for p in (ROOT / "app_cache").glob("*/meta.json")]
    assert len(metas) >= 4 and all(m["video"].startswith("videos/") and ":" not in m["video"] for m in metas)


def test_home_button_returns_to_landing_page_from_every_step():
    for step in ("video", "durus", "risk", "sure", "zor"):
        at = _run("squat.mp4", step)
        btn = next(b for b in at.button if b.key == "anabtn")
        btn.click().run(timeout=120)
        assert not at.exception
        assert "Bir telefon videosundan" in _md(at), step              # açılış sayfasının başlığı
        assert at.session_state["adim"] == "giris"

