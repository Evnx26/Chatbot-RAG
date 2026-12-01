import re
import uuid

import pytest

from app import db
from app.catalog.search import (
    SearchCatalogArgs,
    Vocabulary,
    catalog_vocabulary,
    format_for_prompt,
    has_usable_filter,
    normalize_args,
    search_catalog,
)

from .test_auth_api import auth, signup
from .test_products_api import upload_csv

CSV = """nama,kategori,gender,harga,deskripsi,gambar,warna,ukuran,stok
Rok Mini Denim,rok,wanita,179000,Rok mini denim,,hitam,S,2
Rok Mini Denim,rok,wanita,179000,,,hitam,M,8
Rok Mini Denim,rok,wanita,179000,,,hitam,L,0
Rok Mini Denim,rok,wanita,179000,,,biru,M,3
Rok Plisket,rok,wanita,149000,Rok plisket pinggang karet,,merah muda,ALL SIZE,6
Kaos Polos Pria,baju,pria,89000,Kaos polos harian,,putih,M,12
Kaos Polos Pria,baju,pria,89000,,,hitam,L,0
Celana Jogger,celana,unisex,139000,Celana santai,,abu-abu,M,4
Diskon_Spesial 100%,aksesoris,unisex,10000,Tanda pagar,,merah,ALL SIZE,1
"""


@pytest.fixture
def shop(client):
    """A Business with the catalog above, plus its id and a vocabulary."""
    token = signup(client, "Toko Cari", "cari@example.com").json()["access_token"]
    assert upload_csv(client, token, CSV).status_code == 200
    business_id = client.get("/auth/me", headers=auth(token)).json()["business"]["id"]
    import uuid

    return uuid.UUID(business_id)


def run(shop, **filters):
    args = SearchCatalogArgs(**filters)
    with db.business_scope(shop) as session:
        return search_catalog(session, shop, normalize_args(args, catalog_vocabulary(session, shop)))


def names(result):
    return [p.name for p in result.products]


def variant_labels(hit):
    return {(v.color, v.size): v.availability for v in hit.matched}


# --- what the Business sells ---


def test_vocabulary_lists_the_real_spellings(shop):
    with db.business_scope(shop) as session:
        vocabulary = catalog_vocabulary(session, shop)
    assert "hitam" in vocabulary.colors and "merah muda" in vocabulary.colors
    assert "ALL SIZE" in vocabulary.sizes and "M" in vocabulary.sizes
    assert set(vocabulary.categories) == {"rok", "baju", "celana", "aksesoris"}


# --- the central cases ---


def test_in_stock_and_sold_out_variants_are_told_apart(shop):
    result = run(shop, category="rok", color="hitam", size="M")
    hit = next(p for p in result.products if p.name == "Rok Mini Denim")
    assert variant_labels(hit) == {("hitam", "M"): "tersedia"}
    sold_out = run(shop, category="rok", color="hitam", size="L")
    hit = next(p for p in sold_out.products if p.name == "Rok Mini Denim")
    assert variant_labels(hit) == {("hitam", "L"): "habis"}


def test_a_product_that_exists_without_the_asked_variant_says_so_and_lists_what_it_has(shop):
    result = run(shop, category="rok", color="hitam", size="XL")
    denim = next(p for p in result.products if p.name == "Rok Mini Denim")
    assert denim.matched == []  # no hitam XL...
    assert {(v.color, v.size) for v in denim.all_variants} >= {("hitam", "S"), ("hitam", "M")}  # ...but these exist
    assert result.identity_matches == 2 and not result.product_not_found


def test_a_product_nobody_sells_is_not_found_and_that_is_a_demand_signal(shop):
    result = run(shop, keyword="jaket")
    assert result.products == [] and result.product_not_found
    assert "tidak ada Product jenis itu" in format_for_prompt(result)


def test_price_filters_and_the_distinction_between_not_found_and_too_expensive(shop):
    cheap = run(shop, category="rok", max_price=160000)
    assert names(cheap) == ["Rok Plisket"]
    none = run(shop, category="rok", max_price=1000)
    assert none.products == [] and not none.product_not_found  # rok exist, just not that cheap
    assert "filter warna, ukuran, atau harga" in format_for_prompt(none)


def test_unisex_products_match_a_gender_filter(shop):
    assert "Celana Jogger" in names(run(shop, gender="pria"))
    assert "Celana Jogger" in names(run(shop, gender="wanita"))


def test_a_color_filter_also_matches_its_shades(shop):
    assert names(run(shop, color="merah")) == ["Diskon_Spesial 100%", "Rok Plisket"]  # "merah muda" is a red


# --- what Visitors actually type ---


@pytest.mark.parametrize("typed, canonical", [("black", "hitam"), ("Hitem", "hitam"), ("BLUE", "biru"), ("hitaam", "hitam")])
def test_colors_in_english_slang_and_with_typos_resolve_to_the_stored_spelling(shop, typed, canonical):
    with db.business_scope(shop) as session:
        normalized = normalize_args(SearchCatalogArgs(color=typed), catalog_vocabulary(session, shop))
    assert normalized.color == canonical


@pytest.mark.parametrize("typed, canonical", [("m", "M"), ("medium", "M"), ("large", "L"), ("free size", "ALL SIZE")])
def test_sizes_resolve_to_the_stored_spelling(typed, canonical):
    assert normalize_args(SearchCatalogArgs(size=typed), Vocabulary()).size == canonical


def test_like_wildcards_in_visitor_text_are_matched_literally(shop):
    assert names(run(shop, keyword="100%")) == ["Diskon_Spesial 100%"]
    assert run(shop, keyword="%").products == []  # a bare % must not match everything
    assert names(run(shop, keyword="diskon_spesial")) == ["Diskon_Spesial 100%"]
    assert run(shop, keyword="k_s").products == []  # "_" is not a wildcard either


def test_numeric_sizes_sent_as_numbers_by_the_model_are_accepted():
    """Observed with the real model: 'celana chino ukuran 32' arrives as size=32 (an int)."""
    args = SearchCatalogArgs.model_validate({"category": "celana", "size": 32})
    assert args.size == "32"
    assert normalize_args(args, Vocabulary()).size == "32"
    assert SearchCatalogArgs.model_validate({"color": 5}).color == "5"  # nothing here may raise


def test_a_call_with_nothing_to_filter_on_is_not_usable():
    assert not has_usable_filter(SearchCatalogArgs())
    assert not has_usable_filter(SearchCatalogArgs(keyword="  "))
    assert has_usable_filter(SearchCatalogArgs(gender="pria"))
    assert has_usable_filter(SearchCatalogArgs(max_price=100000))


# --- the finished text handed to the model ---


def test_the_prompt_text_has_formatted_prices_and_labels(shop):
    text = format_for_prompt(run(shop, category="rok", color="hitam", size="M"))
    assert "Rp179.000" in text
    assert "hitam M: tersedia" in text
    assert "hitam L: habis" in text  # the full variant list is there for context


def test_stock_numbers_never_reach_the_prompt_text(shop):
    text = format_for_prompt(run(shop, category="rok"))
    variant_lines = [line for line in text.splitlines() if "Variant" in line]
    assert variant_lines
    for line in variant_lines:  # "hitam M: <label>", never "hitam M: 8"
        assert re.search(r": \d", line) is None
    assert "stok" not in text.lower()
    for label in ("tersedia", "tinggal sedikit", "habis"):
        assert label in text


def test_a_color_only_question_lists_only_products_that_come_in_that_color(shop):
    assert names(run(shop, color="hitam")) == ["Kaos Polos Pria", "Rok Mini Denim"]
    assert run(shop, color="ungu").products == []
    assert "tidak ada Product yang cocok" in format_for_prompt(run(shop, color="ungu"))


def test_results_are_capped_so_the_prompt_stays_small(client):
    from app.catalog.search import MAX_PRODUCTS

    token = signup(client, "Toko Besar", "besar@example.com").json()["access_token"]
    rows = "".join(f"Kaos {i:02d},baju,pria,50000,,,putih,M,3\n" for i in range(MAX_PRODUCTS + 5))
    upload_csv(client, token, "nama,kategori,gender,harga,deskripsi,gambar,warna,ukuran,stok\n" + rows)
    import uuid

    business_id = uuid.UUID(client.get("/auth/me", headers=auth(token)).json()["business"]["id"])
    result = run(business_id, category="baju")
    assert len(result.products) == MAX_PRODUCTS and result.total_matches == MAX_PRODUCTS + 5
    assert f"ditampilkan {MAX_PRODUCTS}" in format_for_prompt(result)


# --- review fixes: colors never turn into other colors; Products without Variants still count ---


def _normalized_color(typed, known):
    return normalize_args(SearchCatalogArgs(color=typed), Vocabulary(colors=known)).color


def test_a_color_that_is_not_sold_is_not_mapped_onto_a_similar_one():
    """Regression: 'biru muda' and 'abu tua' both became 'biru tua' and the bot said it was sold."""
    known = ["biru tua", "abu-abu", "hitam", "merah"]
    assert _normalized_color("biru muda", known) == "biru muda"
    assert _normalized_color("abu tua", known) == "abu tua"
    assert _normalized_color("merah muda", known) == "merah muda"
    assert _normalized_color("ibu", ["abu"]) == "ibu"  # short words are never "fixed"


def test_real_typos_in_color_names_are_still_fixed_per_word():
    known = ["biru tua", "hitam", "krem"]
    assert _normalized_color("hitaam", known) == "hitam"
    assert _normalized_color("biruu tua", known) == "biru tua"
    assert _normalized_color("hitam", known) == "hitam"


def test_an_unsold_color_gives_no_variant_so_the_answer_is_not_there(shop):
    result = run(shop, category="rok", color="ungu")
    assert all(not hit.matched for hit in result.products) and not result.product_not_found


def test_products_without_variants_count_as_something_the_business_sells(client):
    token = signup(client, "Toko Tas", "tas@example.com").json()["access_token"]
    client.post(
        "/products",
        json={"name": "Tas Kanvas", "category": "aksesoris", "gender": "unisex", "price": 99000, "variants": []},
        headers=auth(token),
    )
    shop_id = uuid.UUID(client.get("/auth/me", headers=auth(token)).json()["business"]["id"])
    with db.business_scope(shop_id) as session:
        vocabulary = catalog_vocabulary(session, shop_id)
    assert vocabulary.categories == ["aksesoris"] and not vocabulary.empty
    assert vocabulary.colors == [] and vocabulary.sizes == []
    result = run(shop_id, keyword="tas")
    assert names(result) == ["Tas Kanvas"] and not result.product_not_found
