"""Per-unit rate speaking: /m² and /m2 → trên mét vuông."""
from __future__ import annotations

import pytest

from vietnormalizer import VietnameseNormalizer, normalize_with_map
from vietnormalizer.processor import VietnameseTextProcessor


def _tts_normalizer() -> VietnameseNormalizer:
    """Normalizer configured for TTS: transliteration and uppercase code spelling off."""
    return VietnameseNormalizer(
        enable_transliteration=False,
        enable_uppercase_code_spelling=False,
    )

# Real listing transcripts from job taBUlPmx0wbVeH5QxiDNY (7 scenes).
ESTELLA_SCENE_TRANSCRIPTS = [
    (
        1,
        "Nắm toàn bộ giỏ hàng cho thuê tại dự án The Estella - Quận 2.",
        "nắm toàn bộ giỏ hàng cho thuê tại dự án the estella quận hai.",
    ),
    (
        2,
        "2 phòng ngủ diện tích 98 - 104m². Giá thuê từ 20 triệu.",
        "hai phòng ngủ diện tích chín mươi tám đến một trăm lẻ bốn mét vuông. giá thuê từ hai mươi triệu.",
    ),
    (
        3,
        "Tiện ích dự án: Gym, hồ bơi, khu BBQ, Tennis Court, Sauna, Party room,...",
        "tiện ích dự án: gym, hồ bơi, khu bbq, tennis court, sauna, party room,.",
    ),
    (
        4,
        "Ban quản lý dự án quốc tế: Savills.",
        "ban quản lý dự án quốc tế: savills.",
    ),
    (
        5,
        "Phí quản lý căn hộ: 15.000/m².",
        "phí quản lý căn hộ: mười lăm nghìn trên mét vuông.",
    ),
    (
        6,
        "Phí đậu xe ô tô: 1.100.000 VND. Phí đậu xe máy: 150.000 VND.",
        "phí đậu xe ô tô: một triệu một trăm nghìn đồng. phí đậu xe máy: một trăm năm mươi nghìn đồng.",
    ),
    (
        7,
        "The Estella là một trong những dự án tại Quận 2 thân thiện với thú cưng.",
        "the estella là một trong những dự án tại quận hai thân thiện với thú cưng.",
    ),
    (
        8,
        "Vận tốc chạy trong hầm tối đa: 5km/h.",
        "vận tốc chạy trong hầm tối đa: năm ki-lô-mét trên giờ.",
    )
]


@pytest.fixture(scope="module")
def normalizer():
    return _tts_normalizer()


@pytest.fixture(scope="module")
def processor():
    return VietnameseTextProcessor()


@pytest.mark.parametrize(
    "scene_order,original,expected_tn",
    ESTELLA_SCENE_TRANSCRIPTS,
    ids=[f"scene-{o}" for o, _, _ in ESTELLA_SCENE_TRANSCRIPTS],
)
def test_estella_listing_scene_transcripts(normalizer, scene_order, original, expected_tn):
    """Voice-path TN for the 8 Estella scene transcriptions (TTS-config normalizer + normalize_with_map)."""
    mapped = normalize_with_map(original, normalizer.normalize)
    assert mapped["normalized_transcript"] == expected_tn
    assert "/m²" not in mapped["normalized_transcript"]
    assert "/m2" not in mapped["normalized_transcript"].lower()
    assert "km/h" not in mapped["normalized_transcript"]


@pytest.mark.parametrize(
    "raw,expected_fragment",
    [
        ("/m²", "trên mét vuông"),
        ("/m2", "trên mét vuông"),
        ("/M2", "trên mét vuông"),
        (" / m²", "trên mét vuông"),
        (" / m2", "trên mét vuông"),
    ],
)
def test_slash_m2_alone_becomes_tren_met_vuong(normalizer, raw, expected_fragment):
    out = normalizer.normalize(raw)
    assert expected_fragment in out
    assert "/m²" not in out
    assert "/m2" not in out.lower()


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("15/m²", "mười lăm trên mét vuông"),
        ("15/m2", "mười lăm trên mét vuông"),
        ("15 / m²", "mười lăm trên mét vuông"),
        ("15 / m2", "mười lăm trên mét vuông"),
        ("15.000/m²", "mười lăm nghìn trên mét vuông"),
        ("15.000/m2", "mười lăm nghìn trên mét vuông"),
        ("15.000 / m²", "mười lăm nghìn trên mét vuông"),
        ("phí 15.000/m2", "phí mười lăm nghìn trên mét vuông"),
    ],
)
def test_number_per_m2_rates(normalizer, raw, expected):
    assert normalizer.normalize(raw) == expected


def test_management_fee_sentence(normalizer):
    out = normalizer.normalize("Phí quản lý căn hộ: 15.000/m².")
    assert out == "phí quản lý căn hộ: mười lăm nghìn trên mét vuông."


@pytest.mark.parametrize(
    "raw",
    [
        "15.000đ/m²",
        "15.000 đồng/m²",
        "15.000đ/m2",
        "đồng/m²",
        "đồng/m2",
    ],
)
def test_currency_per_m2_contains_dong_tren_met_vuong(normalizer, raw):
    out = normalizer.normalize(raw)
    assert "đồng trên mét vuông" in out
    assert "/m²" not in out
    assert "/m2" not in out.lower()


def test_glued_area_without_slash_still_met_vuong(normalizer):
    assert normalizer.normalize("104m²") == "một trăm lẻ bốn mét vuông"
    assert normalizer.normalize("104m2") == "một trăm lẻ bốn mét vuông"


def test_processor_convert_per_square_meter_rates_direct(processor):
    assert processor.convert_per_square_meter_rates("giá/m²") == "giá trên mét vuông"
    assert processor.convert_per_square_meter_rates("giá/m2") == "giá trên mét vuông"
    assert processor.convert_per_square_meter_rates("/m²") == " trên mét vuông"
    assert processor.convert_per_square_meter_rates("a / m2 b") == "a  trên mét vuông b"
    # Must not rewrite speed units that only share a slash.
    assert processor.convert_per_square_meter_rates("km/h") == "km/h"
