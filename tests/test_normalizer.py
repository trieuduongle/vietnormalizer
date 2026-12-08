#!/usr/bin/env python3
"""
Tests and demo script for Vietnamese Normalizer library.
Run with: pytest test_normalizer.py -v
Or demo:   python test_normalizer.py
"""

import pytest
from vietnormalizer import (
    VietnameseNormalizer,
    map_normalized_captions_to_original,
    normalize_with_map,
    tokenize_original,
)


def _tts_normalizer() -> VietnameseNormalizer:
    """Normalizer configured for TTS: transliteration and uppercase code spelling off."""
    return VietnameseNormalizer(
        enable_transliteration=False,
        enable_uppercase_code_spelling=False,
    )


# --- Pytest tests (collected by pytest) ---

@pytest.fixture
def normalizer():
    return VietnameseNormalizer()


def test_date_normalization(normalizer):
    """Date 25/12/2023 is normalized to words."""
    out = normalizer.normalize("Hôm nay là 25/12/2023")
    assert "hai mươi lăm" in out
    assert "tháng mười hai" in out
    assert "năm hai nghìn" in out or "2023" not in out


def test_time_normalization(normalizer):
    """Time 14:30 is normalized to words."""
    out = normalizer.normalize("Cuộc họp lúc 14:30")
    assert "mười bốn" in out or "14" not in out
    assert "ba mươi" in out or "30" not in out


def test_currency_normalization(normalizer):
    """Currency with thousand separators is normalized."""
    out = normalizer.normalize("Giá là 1.500.000 đồng")
    assert "đồng" in out
    assert "1.500.000" not in out


def test_percentage_normalization(normalizer):
    """Percentage 25% is normalized."""
    out = normalizer.normalize("Tăng 25% so với năm ngoái")
    assert "phần trăm" in out
    assert "25%" not in out


def test_standalone_number(normalizer):
    """Standalone number 123 is normalized to words."""
    out = normalizer.normalize("Tôi có 123 quyển sách")
    assert "một trăm hai mươi ba" in out
    assert " 123 " not in out


def test_birthdate_normalization(normalizer):
    """Date 15/08/1990 is normalized."""
    out = normalizer.normalize("Sinh nhật vào 15/08/1990")
    assert "15" not in out or "mười lăm" in out
    assert "08" not in out or "tám" in out


def test_currency_per_unit_rate(normalizer):
    """15.000đ/m² expands with trên + unit."""
    out = normalizer.normalize("Phí quản lý 15.000đ/m²")
    assert "mười lăm nghìn đồng" in out
    assert "trên" in out
    assert "mét vuông" in out
    assert "/m" not in out


def test_number_unit_range(normalizer):
    """98 - 104m² joins with đến."""
    out = normalizer.normalize("Căn hộ có 2 phòng ngủ diện tích 98 - 104m²")
    assert "chín mươi tám đến một trăm lẻ bốn mét vuông" in out
    assert "hai phòng ngủ" in out


def test_real_estate_pn_abbrevs(normalizer):
    """2pn / bare pn expand to phòng ngủ."""
    assert "hai phòng ngủ" in normalizer.normalize("căn 2pn")
    assert "hai phòng ngủ" in normalizer.normalize("căn 2 pn")
    assert "ba phòng ngủ" in normalizer.normalize("căn 3PN")
    assert "hai phòng ngủ" in normalizer.normalize("căn 2p.n")
    assert "phòng ngủ" in normalizer.normalize("loại pn đẹp")


def test_uppercase_code_spelling_flag():
    """BBQ spelling can be disabled (transliteration off so bbq is not rewritten)."""
    on = VietnameseNormalizer(enable_transliteration=False)
    off = VietnameseNormalizer(
        enable_transliteration=False,
        enable_uppercase_code_spelling=False,
    )
    assert "bê bê cu" in on.normalize("khu BBQ")
    assert "bbq" in off.normalize("khu BBQ")
    assert "bê bê cu" not in off.normalize("khu BBQ")


def test_default_skips_non_vietnamese_dictionary():
    """Default matches TS embeds: no 17k CSV replacements (Estella/layout stay English)."""
    tts = _tts_normalizer()
    out = tts.normalize("The Estella layout resort gym Savills")
    assert "estella" in out
    assert "layout" in out
    assert "resort" in out
    assert "gym" in out
    assert "savills" in out
    assert "ét-ten-la" not in out
    assert "lay-aut" not in out


def test_opt_in_non_vietnamese_dictionary():
    """Passing data_dir loads optional non-vietnamese-words.csv."""
    from pathlib import Path

    data_dir = Path(__file__).resolve().parents[1] / "vietnormalizer" / "data"
    n = VietnameseNormalizer(
        data_dir=str(data_dir),
        enable_transliteration=False,
        enable_uppercase_code_spelling=False,
    )
    out = n.normalize("The Estella")
    assert "ét-ten-la" in out or "đơ" in out


def test_real_estate_acronyms_dt_pkd():
    """DT / PKD expand via acronym CSV (uppercase codes)."""
    n = _tts_normalizer()
    assert "diện tích" in n.normalize("DT 100m2")
    assert "phòng kinh doanh" in n.normalize("liên hệ PKD")


def test_tokenize_original_joins_pn_and_glued_units():
    assert tokenize_original("diện tích 98 - 104m²") == [
        "diện",
        "tích",
        "98",
        "-",
        "104m²",
    ]
    assert tokenize_original("căn 2 pn đẹp") == ["căn", "2pn", "đẹp"]
    assert tokenize_original("phí 15.000đ/m²") == ["phí", "15.000đ/m²"]


def test_normalize_with_map_number_unit_range():
    n = _tts_normalizer()
    r = normalize_with_map("diện tích 98 - 104m²", n.normalize)
    assert "chín mươi tám đến một trăm lẻ bốn mét vuông" in r["normalized_transcript"]
    seg98 = next(s for s in r["normalized_segments"] if s.original == "98")
    seg_dash = next(s for s in r["normalized_segments"] if s.original == "-")
    seg_area = next(s for s in r["normalized_segments"] if s.original == "104m²")
    tokens = r["normalized_tokens"]
    assert " ".join(tokens[seg98.normalized_start : seg98.normalized_end]) == "chín mươi tám"
    assert " ".join(tokens[seg_dash.normalized_start : seg_dash.normalized_end]) == "đến"
    assert "mét vuông" in " ".join(
        tokens[seg_area.normalized_start : seg_area.normalized_end]
    )


def test_normalize_with_map_pn_and_caption_mapping():
    n = _tts_normalizer()
    r = normalize_with_map("căn 2pn", n.normalize)
    assert "hai phòng ngủ" in r["normalized_transcript"]
    seg = next(s for s in r["normalized_segments"] if s.original == "2pn")
    assert (
        " ".join(
            r["normalized_tokens"][seg.normalized_start : seg.normalized_end]
        )
        == "hai phòng ngủ"
    )
    tn_captions = [
        {"word": w, "start_time": float(i), "end_time": float(i + 1)}
        for i, w in enumerate(r["normalized_tokens"])
    ]
    mapped = map_normalized_captions_to_original(
        tn_captions, r["normalized_segments"]
    )
    assert [c["word"] for c in mapped] == ["căn", "2pn"]
    pn = next(c for c in mapped if c["word"] == "2pn")
    assert pn["end_time"] - pn["start_time"] == 3


# --- Demo (run with python test_normalizer.py) ---

def main():
    """Print demo normalizations."""
    print("Initializing Vietnamese Normalizer...")
    normalizer = VietnameseNormalizer()

    test_cases = [
        "Hôm nay là 25/12/2023",
        "Cuộc họp lúc 14:30",
        "Giá là 1.500.000 đồng",
        "Tăng 25% so với năm ngoái",
        "Tôi có 123 quyển sách",
        "Sinh nhật vào 15/08/1990",
    ]

    print("\n" + "=" * 60)
    print("Testing Vietnamese Text Normalization")
    print("=" * 60 + "\n")

    for i, text in enumerate(test_cases, 1):
        normalized = normalizer.normalize(text)
        print(f"Test {i}:")
        print(f"  Input:    {text}")
        print(f"  Output:   {normalized}")
        print()


if __name__ == "__main__":
    main()

