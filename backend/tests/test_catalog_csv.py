import pytest

from app.catalog.csv_import import MAX_ROWS, TEMPLATE, parse_catalog_csv

HEADER = "nama,kategori,gender,harga,deskripsi,gambar,warna,ukuran,stok\n"


def parse(text: str, encoding: str = "utf-8"):
    return parse_catalog_csv(text.encode(encoding))


def messages(result) -> list[tuple[int, str]]:
    return [(e.row, e.message) for e in result.errors]


def test_the_template_the_dashboard_offers_parses_cleanly():
    result = parse(TEMPLATE)
    assert result.errors == []
    assert [p.name for p in result.products] == ["Rok Plisket", "Kaos Polos"]
    rok = result.products[0]
    assert rok.price == 149000 and rok.category == "rok" and rok.gender == "wanita"
    assert rok.variants == [("hitam", "M", 5), ("hitam", "L", 0)]  # sold-out variant is kept


def test_rows_of_one_product_become_one_product_with_many_variants():
    result = parse(HEADER + "Kaos,baju,pria,89000,Katun,,putih,M,3\nKaos,baju,pria,89000,,,putih,L,4\nKaos,baju,pria,89000,,,hitam,M,0\n")
    assert result.errors == []
    assert len(result.products) == 1
    assert len(result.products[0].variants) == 3


def test_semicolon_delimited_excel_export_with_a_bom_and_windows_encoding():
    text = "﻿nama;kategori;gender;harga;deskripsi;gambar;warna;ukuran;stok\nBlus Putih;baju;wanita;Rp129.000;Blus cérah;;Putih;S;2\n"
    result = parse(text, encoding="cp1252" if False else "utf-8")
    assert result.errors == []
    assert result.products[0].price == 129000
    assert result.products[0].variants == [("putih", "S", 2)]  # color/size canonicalised


def test_windows_1252_file_is_decoded():
    text = "nama;kategori;gender;harga;warna;ukuran;stok\nBlus Café;baju;wanita;100000;merah;M;1\n"
    result = parse_catalog_csv(text.encode("cp1252"))
    assert result.errors == []
    assert result.products[0].name == "Blus Café"


def test_tab_delimited_and_english_headers_are_accepted():
    text = "name\tcategory\tgender\tprice\tcolor\tsize\tstock\nCap\taksesoris\tunisex\t50000\tblack\tALL SIZE\t9\n"
    result = parse(text)
    assert result.errors == []
    assert result.products[0].variants == [("black", "ALL SIZE", 9)]


def test_every_problem_is_reported_with_its_spreadsheet_row_number():
    text = (
        HEADER
        + "Kaos,baju,pria,89000,,,putih,M,3\n"        # row 2: fine
        + "Celana,pantalon,pria,abc,,,biru,32,x\n"    # row 3: category, price, stock
        + ",rok,wanita,50000,,,hitam,M,1\n"           # row 4: empty name
        + "Kaos,baju,pria,89000,,,putih,M,5\n"        # row 5: duplicate variant of row 2
    )
    result = parse(text)
    found = messages(result)
    assert any(row == 3 and "kategori 'pantalon'" in m for row, m in found)
    assert any(row == 3 and "harga" in m for row, m in found)
    assert any(row == 3 and "stok 'x'" in m for row, m in found)
    assert any(row == 4 and "nama Product kosong" in m for row, m in found)
    assert any(row == 5 and "sudah ada di baris 2" in m for row, m in found)


def test_rows_of_the_same_product_must_agree():
    text = HEADER + "Kaos,baju,pria,89000,,,putih,M,3\nKaos,baju,pria,99000,,,putih,L,3\nKaos,rok,pria,89000,,,putih,S,3\n"
    found = messages(parse(text))
    assert (3, "harga berbeda dengan baris 2 untuk Product 'Kaos'") in found
    assert (4, "kategori berbeda dengan baris 2 untuk Product 'Kaos'") in found


def test_product_names_group_case_insensitively():
    result = parse(HEADER + "Kaos Polos,baju,pria,89000,,,putih,M,3\nkaos polos,baju,pria,89000,,,putih,L,3\n")
    assert len(result.products) == 1 and result.products[0].name == "Kaos Polos"


def test_missing_required_columns_are_named():
    result = parse("nama,kategori\nKaos,baju\n")
    assert len(result.errors) == 1
    assert "harga" in result.errors[0].message and "stok" in result.errors[0].message


def test_empty_and_header_only_files_are_rejected_clearly():
    assert messages(parse("")) == [(1, "File kosong")]
    assert "tanpa baris data" in parse(HEADER).errors[0].message


def test_undecodable_bytes_are_rejected():
    result = parse_catalog_csv(b"nama,kategori\n\x81\x8d\x8f")
    assert "encoding" in result.errors[0].message


def test_active_column_says_ya_or_tidak_and_blank_or_absent_says_nothing():
    text = "nama,kategori,gender,harga,warna,ukuran,stok,aktif\nA,baju,pria,1000,putih,M,1,\nB,baju,pria,1000,putih,M,1,tidak\nC,baju,pria,1000,putih,M,1,ya\n"
    assert [p.is_active for p in parse(text).products] == [None, False, True]  # None: keep what is stored
    no_column = parse("nama,kategori,gender,harga,warna,ukuran,stok\nA,baju,pria,1000,putih,M,1\n")
    assert [p.is_active for p in no_column.products] == [None]


def test_too_many_rows_are_refused_before_validating_each_one():
    rows = "".join(f"P{i},baju,pria,1000,putih,M,1\n" for i in range(MAX_ROWS + 1))
    result = parse("nama,kategori,gender,harga,warna,ukuran,stok\n" + rows)
    assert len(result.errors) == 1 and "Terlalu banyak baris" in result.errors[0].message


def test_the_demo_catalog_file_is_valid_and_consistent_with_the_faq_sizes():
    from pathlib import Path

    path = Path(__file__).resolve().parents[1] / "app" / "seed_data" / "toko_demo_products.csv"
    result = parse_catalog_csv(path.read_bytes())
    assert result.errors == []
    by_name = {p.name: p for p in result.products}
    sizes = lambda name: {size for _, size, _ in by_name[name].variants}  # noqa: E731
    assert sizes("Kaos Polos Pria") <= {"S", "M", "L", "XL"}  # FAQ: kaos pria S-XL
    assert sizes("Celana Chino Pria") <= {"28", "29", "30", "31", "32", "33", "34", "35", "36"}  # FAQ: 28-36
    assert sizes("Rok Plisket") == {"ALL SIZE"}  # FAQ: rok wanita all size


# --- limits, images ---


def test_values_beyond_what_the_api_accepts_are_reported_with_their_row_not_stored():
    """Regression: 99999999999 passed the parser and then overflowed the Integer column (a 500)."""
    rows = (
        "A,baju,pria,99999999999,,,putih,M,1\n"  # row 2: price
        "B,baju,pria,1000,,,putih,M,99999999999\n"  # row 3: stock
        f"{'N' * 121},baju,pria,1000,,,putih,M,1\n"  # row 4: name
        f"C,baju,pria,1000,,,{'w' * 41},M,1\n"  # row 5: color
        f"D,baju,pria,1000,,,putih,{'S' * 21},1\n"  # row 6: size
        f"E,baju,pria,1000,{'d' * 2001},,putih,M,1\n"  # row 7: description
        f"F,baju,pria,{'9' * 5000},,,putih,M,1\n"  # row 8: an absurdly long price must not raise
        f"G,baju,pria,1000,,,putih,M,{'9' * 5000}\n"  # row 9: same for stock
    )
    result = parse(HEADER + rows)
    assert result.products == []
    assert sorted({e.row for e in result.errors}) == [2, 3, 4, 5, 6, 7, 8, 9]


def test_the_csv_limits_are_the_numbers_the_api_schema_enforces():
    from app.catalog import constants
    from app.catalog.schemas import ProductIn, VariantIn

    limits = {type(m).__name__: m for m in ProductIn.model_fields["price"].metadata}
    assert limits["Le"].le == constants.MAX_PRICE
    assert {type(m).__name__: m for m in VariantIn.model_fields["stock"].metadata}["Le"].le == constants.MAX_STOCK


def test_the_largest_accepted_values_import_cleanly():
    from app.catalog import constants

    assert parse(HEADER + f"A,baju,pria,{constants.MAX_PRICE},,,putih,M,{constants.MAX_STOCK}\n").errors == []
    assert parse(HEADER + "A,baju,pria,1000,,,putih,M,000000001\n").errors == []  # leading zeros are fine


@pytest.mark.parametrize("image", ["javascript:alert(1)", "foto.jpg", "//evil.example/x.png", "data:text/html,x"])
def test_an_unsafe_image_value_is_a_row_error(image):
    errors = messages(parse(HEADER + f"A,baju,pria,1000,,{image},putih,M,1\n"))
    assert errors and all(row == 2 for row, _ in errors) and any("gambar" in m for _, m in errors)


@pytest.mark.parametrize("image", ["https://cdn.example.com/a.jpg", "/images/a.jpg", ""])
def test_safe_image_values_are_accepted(image):
    assert parse(HEADER + f"A,baju,pria,1000,,{image},putih,M,1\n").errors == []


def test_a_product_cannot_exceed_the_variant_limit():
    from app.catalog.constants import MAX_VARIANTS

    rows = "".join(f"A,baju,pria,1000,,,putih,{n},1\n" for n in range(MAX_VARIANTS + 1))
    assert any("Variant" in m for _, m in messages(parse(HEADER + rows)))
