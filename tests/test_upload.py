"""Video yükleme altyapısı testleri (src/upload.py). Test videoları ffmpeg ile anlık üretilir; dış dosya gerekmez.
Hesaplama mantığına dokunmaz: yalnızca hazırlama, bilgi okuma, kalite denetimi ve geçici dosya temizliği sınanır."""
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
import upload  # noqa: E402


def _make(path, seconds, size="640x1138", fps=30, codec="libx264", extra=()):
    cmd = [upload.ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi",
           "-i", f"testsrc=duration={seconds}:size={size}:rate={fps}", "-c:v", codec, "-pix_fmt", "yuv420p", *extra, str(path)]
    subprocess.run(cmd, check=True, timeout=120)
    return path


@pytest.fixture(scope="module")
def vid(tmp_path_factory):
    d = tmp_path_factory.mktemp("vids")
    return {"mp4": _make(d / "a.mp4", 4), "small": _make(d / "s.mp4", 4, size="320x568"),
            "long": _make(d / "l.mp4", 8, size="320x568", fps=15),
            "hevc": _make(d / "h.mov", 4, codec="libx265", extra=("-tag:v", "hvc1"))}


def test_probe_reads_basic_info(vid):
    i = upload.probe(vid["mp4"])
    assert i["readable"] and (i["width"], i["height"]) == (640, 1138)
    assert i["duration_s"] == pytest.approx(4.0, abs=0.2) and i["fps"] == pytest.approx(30, abs=0.5)


def test_probe_rejects_non_video(tmp_path):
    f = tmp_path / "x.mp4"
    f.write_text("bu bir video değil")
    with pytest.raises(upload.UploadError):
        upload.probe(f)


def test_plan_flags(vid):
    big, small = upload.probe(vid["mp4"]), upload.probe(vid["small"])
    assert upload.plan(big)["scale"] and not upload.plan(small)["scale"]
    assert not upload.plan(big)["trim"] and upload.plan(big, 2.0)["trim"]
    unreadable = dict(big, readable=False)
    assert upload.plan(unreadable)["convert"]


def test_prepare_always_reencodes_to_constant_fps(vid, tmp_path):
    info = upload.probe(vid["small"])          # küçük, H.264: dönüşüme gerek yok ama CFR yine de uygulanır
    out, ops = upload.prepare(vid["small"], tmp_path, "up_x", info)
    assert ops == ["cfr"] and upload.probe(out)["fps"] == pytest.approx(30, abs=0.5)


def test_high_fps_source_is_capped_to_30(tmp_path):
    src = _make(tmp_path / "f60.mp4", 4, size="320x568", fps=60)
    out, ops = upload.prepare(src, tmp_path, "up_f", upload.probe(src))
    o = upload.probe(out)
    assert o["fps"] == pytest.approx(30, abs=0.5) and o["duration_s"] == pytest.approx(4.0, abs=0.2)


def test_vfr_video_gets_correct_duration_and_frame_count(tmp_path):
    """Kareleri düzensiz aralıklarla atılmış (VFR) video: sonuç sabit fps olmalı, kare sayısı / fps = gerçek süre."""
    src = tmp_path / "vfr.mp4"
    cmd = [upload.ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc=duration=10:size=320x568:rate=30",
           "-vf", "select='lt(mod(n,10),3)+gt(mod(n,10),7)'", "-fps_mode", "passthrough", "-c:v", "libx264", "-pix_fmt", "yuv420p", str(src)]
    subprocess.run(cmd, check=True, timeout=120)
    out, ops = upload.prepare(src, tmp_path, "up_v", upload.probe(src))
    o = upload.probe(out)
    assert "cfr" in ops and o["duration_s"] == pytest.approx(10.0, abs=0.4)
    assert o["n_frames"] / o["fps"] == pytest.approx(10.0, abs=0.4)


def test_prepare_scales_long_side_to_720(vid, tmp_path):
    out, ops = upload.prepare(vid["mp4"], tmp_path, "up_y", upload.probe(vid["mp4"]))
    i = upload.probe(out)
    assert "scale" in ops and max(i["width"], i["height"]) == upload.MAX_SIDE and i["width"] % 2 == 0


def test_prepare_trims_to_first_seconds(vid, tmp_path):
    out, ops = upload.prepare(vid["long"], tmp_path, "up_z", upload.probe(vid["long"]), max_seconds=3)
    assert "trim" in ops and upload.probe(out)["duration_s"] == pytest.approx(3.0, abs=0.3)


def test_prepare_hevc_mov_becomes_h264_mp4(vid, tmp_path):
    out, ops = upload.prepare(vid["hevc"], tmp_path, "up_h", upload.probe(vid["hevc"]), force_convert=True)
    assert "convert" in ops and out.suffix == ".mp4" and upload.probe(out)["codec"] in ("h264", "avc1")


def test_content_hash_is_content_based(tmp_path):
    a, b, c = tmp_path / "a.bin", tmp_path / "b.bin", tmp_path / "c.bin"
    a.write_bytes(b"x" * 5000)
    b.write_bytes(b"x" * 5000)
    c.write_bytes(b"x" * 4999 + b"y")
    assert upload.content_hash(a) == upload.content_hash(b) != upload.content_hash(c)


def test_make_key_includes_prepare_settings_and_roundtrips():
    k, k30 = upload.make_key("abc"), upload.make_key("abc", 30.0)
    assert k == f"up_abc_f{upload.MAX_FPS:g}s{upload.MAX_SIDE}" and k30 == k + "_30s"
    assert upload.cache_key_for(f"x/{k30}.mp4") == k30        # hazırlama ayarı değişirse anahtar da değişir (eski önbellek eşleşmez)


def test_cache_key_only_for_uploads():
    assert upload.cache_key_for("C:/x/up_abc_30s.mp4") == "up_abc_30s"
    assert upload.cache_key_for("videos/squat.mp4") is None      # hazır videolar eskisi gibi işlenir


def _lm(n, det_frac):
    d = np.zeros(n, bool)
    d[: int(n * det_frac)] = True
    return pd.DataFrame({"detected": d})


def _series(n, vis_frac):
    v = np.zeros(n)
    v[: int(n * vis_frac)] = 1.0
    return pd.DataFrame({"trunk_vis": v})


@pytest.mark.parametrize("det,vis,level", [(1.0, 1.0, "ok"), (0.9, 0.5, "warn"), (0.5, 1.0, "warn"), (0.1, 0.1, "fail"), (0.0, 0.0, "fail")])
def test_assess_levels(det, vis, level):
    q = upload.assess(_lm(100, det), {"reliable": True}, _series(100, vis) if det >= 0.3 else None, 15.0)
    assert q["level"] == level and (level == "ok") == (not q["messages"])


def test_assess_direction_and_short_video_warnings():
    q = upload.assess(_lm(100, 1.0), {"reliable": False}, _series(100, 1.0), 15.0)
    assert q["level"] == "warn" and any("yön" in m for m in q["messages"])
    q = upload.assess(_lm(100, 1.0), {"reliable": True}, _series(100, 1.0), 2.0)
    assert q["level"] == "warn" and any("kısa" in m for m in q["messages"])


def test_session_temp_cleanup():
    t = upload.SessionTemp()
    d = t.dir
    (d / "f.txt").write_text("x")
    assert d.exists()
    t.cleanup()
    assert not d.exists()


def test_sweep_stale_removes_only_old(tmp_path, monkeypatch):
    monkeypatch.setattr(upload, "TEMP_ROOT", tmp_path)
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir()
    new.mkdir()
    import os
    t = old.stat().st_mtime - 7 * 3600
    os.utime(old, (t, t))
    upload.sweep_stale(6)
    assert not old.exists() and new.exists()
