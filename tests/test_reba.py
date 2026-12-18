"""REBA modülü testleri: elle hesaplanmış örnek duruşlar + madde kuralları + sınır bayrakları."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
import reba  # noqa: E402
from reba import RebaInput, score  # noqa: E402
from reba_examples import EXAMPLES  # noqa: E402


@pytest.mark.parametrize("name,desc,inp,expected", EXAMPLES, ids=[e[0] for e in EXAMPLES])
def test_example_postures(name, desc, inp, expected):
    out = score(inp)
    for key, val in expected.items():
        assert out[key] == val, f"{name} ({desc}): {key} = {out[key]}, beklenen {val}"
    assert not out["uses_unverified_cell"], "örnekler doğrulanmamış hücre kullanmamalı"


def test_at_least_eight_examples():
    assert len(EXAMPLES) >= 8


def test_tables_shape_and_range():
    assert len(reba.TABLE_A) == 5 and all(len(r) == 3 and all(len(c) == 4 for c in r) for r in reba.TABLE_A)
    assert len(reba.TABLE_B) == 6 and all(len(r) == 2 and all(len(c) == 3 for c in r) for r in reba.TABLE_B)
    assert len(reba.TABLE_C) == 12 and all(len(r) == 12 for r in reba.TABLE_C)
    # Tablo C her satırda ve sütunda azalmamalı (daha kötü puan daha düşük sonuç vermez)
    for a in range(12):
        assert all(reba.TABLE_C[a][b] <= reba.TABLE_C[a][b + 1] for b in range(11))
    for b in range(12):
        assert all(reba.TABLE_C[a][b] <= reba.TABLE_C[a + 1][b] for a in range(11))


@pytest.mark.parametrize("angle,expected", [(0, 1), (5, 1), (-5, 1), (5.1, 2), (-5.1, 2), (20, 2), (20.1, 3),
                                            (-20, 2), (-20.1, 3), (60, 3), (60.1, 4), (100, 4)])
def test_trunk_bands(angle, expected):
    assert reba.trunk_score(angle) == expected


@pytest.mark.parametrize("angle,expected", [(0, 1), (20, 1), (-20, 1), (20.1, 2), (-25, 2), (45, 2), (45.1, 3),
                                            (90, 3), (90.1, 4)])
def test_upper_arm_bands(angle, expected):
    assert reba.upper_arm_score(angle) == expected


def test_upper_arm_adjustments_clamped():
    assert reba.upper_arm_score(0, supported=True) == 1          # en az 1
    assert reba.upper_arm_score(120, abducted=True, shoulder_raised=True) == 6


@pytest.mark.parametrize("angle,expected", [(59.9, 2), (60, 1), (100, 1), (100.1, 2), (0, 2)])
def test_lower_arm(angle, expected):
    assert reba.lower_arm_score(angle) == expected


def test_knee_suggestion_and_unmeasured():
    assert reba.knee_add_suggestion(29) == 0
    assert reba.knee_add_suggestion(30) == 1
    assert reba.knee_add_suggestion(60) == 1
    assert reba.knee_add_suggestion(61) == 2
    assert reba.knee_add_suggestion(45, ankle_ok=False) is None
    assert reba.knee_add_suggestion(float("nan")) is None
    with pytest.raises(ValueError):            # öneri yok ve kullanıcı onaylamadı -> puanlanamaz
        score(RebaInput(trunk_deg=10, upper_arm_deg=0, elbow_deg=80, knee_deg=45, ankle_ok=False))


def test_load_and_risk_levels():
    assert [reba.load_score(k) for k in (4.9, 5, 10, 10.1)] == [0, 1, 1, 2]
    assert reba.load_score(3, shock=True) == 1
    assert [reba.risk_level(s)[0] for s in (1, 2, 3, 4, 7, 8, 10, 11, 15)] == [
        "İhmal edilebilir", "Düşük", "Düşük", "Orta", "Orta", "Yüksek", "Yüksek", "Çok yüksek", "Çok yüksek"]


def test_boundary_flags():
    out = score(RebaInput(trunk_deg=57, upper_arm_deg=88, elbow_deg=80, knee_deg=10))
    assert "gövde sınıra yakın (60°)" in out["flags"] and "üst kol sınıra yakın (90°)" in out["flags"]
    out = score(RebaInput(trunk_deg=40, upper_arm_deg=0, elbow_deg=80, knee_deg=10))
    assert out["flags"] == []
    out = score(RebaInput(trunk_deg=40, upper_arm_deg=0, elbow_deg=80, knee_deg=10, ankle_ok=False, knee_add_user=0))
    assert out["flags"] == ["diz ölçülemedi"]


def test_table_b_upper_arm_1_lower_arm_1_wrist_3_is_2():
    """Tablo B (üst kol 1, alt kol 1, bilek 3) = 2: ergo-plus REBA çalışma sayfası (Cornell slaytında 3 yazıyor, DECISIONS.md).
    Bilek 1-2-3 sırası 1, 2, 2 olmalı; tablo bilekte azalmaz."""
    assert reba.TABLE_B[0][0] == [1, 2, 2]
    assert all(r[i] <= r[i + 1] for ua in reba.TABLE_B for r in ua for i in range(2))
