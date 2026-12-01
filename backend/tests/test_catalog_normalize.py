import pytest

from app.catalog.constants import availability
from app.catalog.normalize import (
    PriceError,
    format_rupiah,
    normalize_color,
    normalize_size,
    parse_price,
    slugify,
)


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("149000", 149000),
        ("149.000", 149000),  # the dot is a thousands separator in Indonesian
        ("Rp149.000", 149000),
        ("Rp 149.000", 149000),
        ("rp. 149.000", 149000),
        ("IDR 149,000", 149000),
        ("1.250.000", 1250000),
        ("149000.00", 149000),
        ("149000,00", 149000),
        ("0", 0),
        (" Rp 149.000 ", 149000),  # non-breaking spaces from a spreadsheet
    ],
)
def test_parse_price_accepts_what_people_type(raw, expected):
    assert parse_price(raw) == expected


@pytest.mark.parametrize("raw", ["", "abc", "149.50", "1,5", "-100", "Rp", "12.34.567", "149.000.5"])
def test_parse_price_rejects_what_is_not_whole_rupiah(raw):
    with pytest.raises(PriceError):
        parse_price(raw)


def test_format_rupiah_uses_dots_for_thousands():
    assert format_rupiah(149000) == "Rp149.000"
    assert format_rupiah(1250000) == "Rp1.250.000"
    assert format_rupiah(0) == "Rp0"


def test_colors_and_sizes_are_canonicalised():
    assert normalize_color("  Hitam  Pekat ") == "hitam pekat"
    assert normalize_size(" all   size ") == "ALL SIZE"
    assert normalize_size("xl") == "XL"


def test_slugify_handles_spaces_accents_and_symbols():
    assert slugify("Rok Plisket Hitam") == "rok-plisket-hitam"
    assert slugify("Kaos  Polos (Premium) & Co.") == "kaos-polos-premium-co"
    assert slugify("Café Crop") == "cafe-crop"
    assert slugify("!!!") == "product"


def test_availability_never_exposes_a_number():
    assert availability(0) == "habis"
    assert availability(1) == "tinggal sedikit"
    assert availability(5) == "tinggal sedikit"
    assert availability(6) == "tersedia"
    assert availability(500) == "tersedia"
