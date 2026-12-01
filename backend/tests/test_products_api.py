import json

import pytest
from sqlalchemy import text

from app.catalog import constants
from app.catalog.csv_import import TEMPLATE
from app.catalog.schemas import Category, Gender
from app.routers import products as products_router

from .test_auth_api import auth, signup

ROK = {
    "name": "Rok Plisket",
    "category": "rok",
    "gender": "wanita",
    "price": 149000,
    "description": "Rok plisket bahan katun",
    "variants": [
        {"color": "Hitam", "size": "m", "stock": 5},
        {"color": "hitam", "size": "L", "stock": 0},
        {"color": "Krem", "size": "M", "stock": 12},
    ],
}
KAOS = {
    "name": "Kaos Polos",
    "category": "baju",
    "gender": "unisex",
    "price": 89000,
    "variants": [{"color": "putih", "size": "L", "stock": 3}],
}


def count(owner_engine, table: str) -> int:
    with owner_engine.connect() as conn:
        return conn.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()


def make_token(client, name="Toko Satu", email="satu@example.com") -> str:
    return signup(client, name, email).json()["access_token"]


def slug_of(client, token) -> str:
    return client.get("/auth/me", headers=auth(token)).json()["business"]["slug"]


def create(client, token, body=ROK):
    res = client.post("/products", json=body, headers=auth(token))
    assert res.status_code == 201, res.text
    return res.json()


def upload_csv(client, token, content: str | bytes, name="produk.csv"):
    data = content.encode() if isinstance(content, str) else content
    return client.post("/products/import", files={"file": (name, data, "text/csv")}, headers=auth(token))


@pytest.fixture
def token(client):
    return make_token(client)


# --- the vocabulary is defined in three places; they must agree ---


def test_literals_constants_and_database_constraints_agree(owner_engine):
    assert set(Category.__args__) == set(constants.CATEGORIES)
    assert set(Gender.__args__) == set(constants.GENDERS)
    with owner_engine.connect() as conn:
        definitions = " ".join(
            conn.execute(
                text("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname IN ('ck_product_category','ck_product_gender')")
            ).scalars()
        )
    for value in (*constants.CATEGORIES, *constants.GENDERS):
        assert f"'{value}'" in definitions


# --- admin CRUD ---


def test_create_normalises_variants_and_lists_them(client, token):
    product = create(client, token)
    assert product["slug"] == "rok-plisket"
    assert [(v["color"], v["size"], v["stock"]) for v in product["variants"]] == [
        ("hitam", "L", 0),
        ("hitam", "M", 5),
        ("krem", "M", 12),
    ]
    listing = client.get("/products", headers=auth(token)).json()
    assert [p["name"] for p in listing] == ["Rok Plisket"]
    assert client.get(f"/products/{product['id']}", headers=auth(token)).json()["price"] == 149000


def test_admin_sees_exact_stock(client, token):
    create(client, token)
    variants = client.get("/products", headers=auth(token)).json()[0]["variants"]
    assert {v["stock"] for v in variants} == {0, 5, 12}


def test_duplicate_names_are_refused_ignoring_case(client, token):
    create(client, token)
    assert client.post("/products", json={**ROK, "name": "rok plisket"}, headers=auth(token)).status_code == 409


def test_update_replaces_fields_and_variants_and_keeps_the_slug_unique(client, token, owner_engine):
    product = create(client, token)
    create(client, token, KAOS)
    changed = {**ROK, "price": 159000, "variants": [{"color": "navy", "size": "S", "stock": 7}]}
    res = client.put(f"/products/{product['id']}", json=changed, headers=auth(token))
    assert res.status_code == 200
    assert res.json()["price"] == 159000
    assert [(v["color"], v["size"]) for v in res.json()["variants"]] == [("navy", "S")]
    assert count(owner_engine, "product_variant") == 2  # old variants are gone, not orphaned
    # Renaming onto another Product's name is a conflict; renaming to a free name is fine.
    assert client.put(f"/products/{product['id']}", json={**changed, "name": "Kaos Polos"}, headers=auth(token)).status_code == 409
    assert client.put(f"/products/{product['id']}", json={**changed, "name": "Rok Baru"}, headers=auth(token)).json()["slug"] == "rok-baru"


def test_delete_removes_the_product_and_its_variants(client, token, owner_engine):
    product = create(client, token)
    assert client.delete(f"/products/{product['id']}", headers=auth(token)).status_code == 204
    assert client.get("/products", headers=auth(token)).json() == []
    assert count(owner_engine, "product_variant") == 0  # cascade, as app_user with RLS on


@pytest.mark.parametrize(
    "patch",
    [
        {"price": -1},
        {"category": "sepatu"},
        {"gender": "anak"},
        {"name": "   "},
        {"image_url": "javascript:alert(1)"},
        {"image_url": "//evil.example/x.png"},
        {"variants": [{"color": "hitam", "size": "M", "stock": -1}]},
        {"variants": [{"color": "Hitam", "size": "m", "stock": 1}, {"color": "hitam", "size": "M", "stock": 2}]},
    ],
)
def test_invalid_products_are_rejected(client, token, patch):
    assert client.post("/products", json={**ROK, **patch}, headers=auth(token)).status_code == 422


def test_safe_image_urls_are_accepted(client, token):
    for url in ("https://cdn.example.com/rok.jpg", "/products/rok.svg"):
        body = {**ROK, "name": f"Rok {url[-6:]}", "image_url": url}
        assert client.post("/products", json=body, headers=auth(token)).json()["image_url"] == url


def test_product_endpoints_require_auth(client):
    for method, path in (("get", "/products"), ("post", "/products"), ("get", "/products/import-template"), ("post", "/products/import")):
        assert getattr(client, method)(path).status_code == 401
    assert client.delete("/products/00000000-0000-0000-0000-000000000000").status_code == 401


# --- CSV import ---


def test_import_creates_products_and_reports_counts(client, token):
    res = upload_csv(client, token, TEMPLATE)
    assert res.status_code == 200
    assert res.json() == {"created": 2, "updated": 0, "variants": 3}
    names = [p["name"] for p in client.get("/products", headers=auth(token)).json()]
    assert names == ["Kaos Polos", "Rok Plisket"]


def test_the_downloadable_template_is_a_valid_import_file(client, token):
    template = client.get("/products/import-template", headers=auth(token))
    assert template.status_code == 200 and template.headers["content-type"].startswith("text/csv")
    assert upload_csv(client, token, template.text).status_code == 200


def test_reimport_updates_in_place_replaces_variants_and_leaves_other_products_alone(client, token, owner_engine):
    create(client, token, KAOS)  # not in the file below
    upload_csv(client, token, TEMPLATE)
    before = {p["name"]: p for p in client.get("/products", headers=auth(token)).json()}
    changed = (
        "nama,kategori,gender,harga,deskripsi,gambar,warna,ukuran,stok\n"
        "Rok Plisket,rok,wanita,159000,,,hitam,M,9\n"
    )
    res = upload_csv(client, token, changed)
    assert res.json() == {"created": 0, "updated": 1, "variants": 1}
    after = {p["name"]: p for p in client.get("/products", headers=auth(token)).json()}
    assert after["Rok Plisket"]["id"] == before["Rok Plisket"]["id"]  # same row, not a duplicate
    assert after["Rok Plisket"]["price"] == 159000
    assert [(v["color"], v["size"], v["stock"]) for v in after["Rok Plisket"]["variants"]] == [("hitam", "M", 9)]
    assert after["Rok Plisket"]["description"] == "Rok plisket bahan katun"  # blank column keeps the old text
    assert after["Kaos Polos"]["variants"] == before["Kaos Polos"]["variants"]  # untouched
    assert count(owner_engine, "product") == 2


def test_a_file_with_any_bad_row_imports_nothing_and_lists_every_problem(client, token, owner_engine):
    bad = (
        "nama,kategori,gender,harga,warna,ukuran,stok\n"
        "Kaos,baju,pria,89000,putih,M,3\n"
        "Celana,pantalon,pria,abc,biru,32,x\n"
    )
    res = upload_csv(client, token, bad)
    assert res.status_code == 422
    detail = res.json()["detail"]
    assert "Tidak ada yang diimpor" in detail["message"]
    assert {e["row"] for e in detail["errors"]} == {3}
    assert len(detail["errors"]) >= 3
    assert count(owner_engine, "product") == 0  # the valid first row was NOT saved


def test_semicolon_excel_export_is_imported(client, token):
    text_ = "nama;kategori;gender;harga;warna;ukuran;stok\nBlus Putih;baju;wanita;Rp129.000;Putih;S;2\n"
    assert upload_csv(client, token, text_).status_code == 200
    assert client.get("/products", headers=auth(token)).json()[0]["price"] == 129000


def test_oversized_import_is_refused(client, token, monkeypatch):
    monkeypatch.setattr(products_router, "MAX_IMPORT_BYTES", 10)
    assert upload_csv(client, token, TEMPLATE).status_code == 413


# --- isolation: Business B must never see or touch Business A's catalog ---


def _a_has_catalog_b_probes(client):
    token_a = make_token(client, "Toko A", "a@example.com")
    token_b = make_token(client, "Toko B", "b@example.com")
    product_a = create(client, token_a)
    upload_csv(client, token_a, TEMPLATE)
    return token_a, token_b, product_a


def _assert_b_is_locked_out(client, token_a, token_b, product_a):
    assert client.get("/products", headers=auth(token_b)).json() == []
    assert client.get(f"/products/{product_a['id']}", headers=auth(token_b)).status_code == 404
    assert client.put(f"/products/{product_a['id']}", json={**ROK, "price": 1}, headers=auth(token_b)).status_code == 404
    assert client.delete(f"/products/{product_a['id']}", headers=auth(token_b)).status_code == 404
    # B importing a Product with A's name creates B's own; A's is untouched.
    own = "nama,kategori,gender,harga,warna,ukuran,stok\nRok Plisket,rok,wanita,1000,merah,S,1\n"
    assert upload_csv(client, token_b, own).json() == {"created": 1, "updated": 0, "variants": 1}
    a_rok = next(p for p in client.get("/products", headers=auth(token_a)).json() if p["name"] == "Rok Plisket")
    assert a_rok["id"] == product_a["id"] and a_rok["price"] == 149000
    assert [p["name"] for p in client.get("/products", headers=auth(token_b)).json()] == ["Rok Plisket"]


def test_catalog_is_isolated_between_businesses_with_rls(client):
    _assert_b_is_locked_out(client, *_a_has_catalog_b_probes(client))


def test_catalog_is_isolated_by_application_filter_without_rls(client, rls_bypassed):
    _assert_b_is_locked_out(client, *_a_has_catalog_b_probes(client))


# --- the public storefront ---


def test_public_catalog_needs_no_login_and_unknown_shops_are_404(client, token):
    create(client, token)
    slug = slug_of(client, token)
    assert client.get(f"/public/businesses/{slug}").json() == {"name": "Toko Satu", "slug": slug}
    assert client.get(f"/public/businesses/{slug}/products").status_code == 200
    assert client.get("/public/businesses/tidak-ada").status_code == 404
    assert client.get("/public/businesses/tidak-ada/products").status_code == 404


def test_public_products_show_labels_never_stock_numbers(client, token):
    create(client, token)
    slug = slug_of(client, token)
    res = client.get(f"/public/businesses/{slug}/products")
    (product,) = res.json()
    assert product["colors"] == ["hitam", "krem"] and product["sizes"] == ["L", "M"]
    labels = {(v["color"], v["size"]): v["availability"] for v in product["variants"]}
    assert labels == {("hitam", "L"): "habis", ("hitam", "M"): "tinggal sedikit", ("krem", "M"): "tersedia"}
    assert product["availability"] == "tersedia"
    assert "stock" not in json.dumps(res.json()) and "stok" not in json.dumps(res.json())


def test_public_catalog_hides_inactive_products_and_filters(client, token):
    create(client, token)
    create(client, token, KAOS)
    create(client, token, {**ROK, "name": "Rok Lama", "is_active": False})
    slug = slug_of(client, token)
    names = lambda params="": [p["name"] for p in client.get(f"/public/businesses/{slug}/products{params}").json()]  # noqa: E731
    assert names() == ["Kaos Polos", "Rok Plisket"]  # inactive one is not shown
    assert names("?category=rok") == ["Rok Plisket"]
    assert names("?gender=pria") == ["Kaos Polos"]  # unisex fits everyone
    assert names("?gender=wanita") == ["Kaos Polos", "Rok Plisket"]
    assert client.get(f"/public/businesses/{slug}/products?category=sepatu").status_code == 422


def test_a_fully_sold_out_product_is_labelled_habis(client, token):
    create(client, token, {**KAOS, "variants": [{"color": "putih", "size": "L", "stock": 0}]})
    (product,) = client.get(f"/public/businesses/{slug_of(client, token)}/products").json()
    assert product["availability"] == "habis"


def _assert_public_shops_do_not_mix(client):
    token_a = make_token(client, "Toko A", "a@example.com")
    token_b = make_token(client, "Toko B", "b@example.com")
    create(client, token_a)
    create(client, token_b, KAOS)
    slug_a, slug_b = slug_of(client, token_a), slug_of(client, token_b)
    assert [p["name"] for p in client.get(f"/public/businesses/{slug_a}/products").json()] == ["Rok Plisket"]
    assert [p["name"] for p in client.get(f"/public/businesses/{slug_b}/products").json()] == ["Kaos Polos"]


def test_public_catalog_never_mixes_businesses_with_rls(client):
    _assert_public_shops_do_not_mix(client)


def test_public_catalog_never_mixes_businesses_by_application_filter_without_rls(client, rls_bypassed):
    _assert_public_shops_do_not_mix(client)


# --- review fixes ---

CSV_HEADER = "nama,kategori,gender,harga,deskripsi,gambar,warna,ukuran,stok\n"


def test_an_import_with_a_huge_price_or_stock_is_a_422_with_row_numbers_not_a_500(client, token):
    res = upload_csv(client, token, CSV_HEADER + "A,baju,pria,99999999999,,,putih,M,1\nB,baju,pria,1000,,,putih,M,99999999999\n")
    assert res.status_code == 422
    assert sorted(e["row"] for e in res.json()["detail"]["errors"]) == [2, 3]
    assert client.get("/products", headers=auth(token)).json() == []


def test_an_import_with_an_unsafe_image_is_rejected_and_stores_nothing(client, token, owner_engine):
    res = upload_csv(client, token, CSV_HEADER + "A,baju,pria,1000,,javascript:alert(1),putih,M,1\n")
    assert res.status_code == 422
    assert count(owner_engine, "product") == 0


def test_a_csv_without_an_active_column_does_not_reactivate_a_hidden_product(client, token):
    product = create(client, token, {**ROK, "is_active": False})
    res = upload_csv(client, token, CSV_HEADER + "Rok Plisket,rok,wanita,159000,,,hitam,M,2\n")  # the template has no aktif column
    assert res.status_code == 200 and res.json()["updated"] == 1
    after = client.get(f"/products/{product['id']}", headers=auth(token)).json()
    assert after["is_active"] is False and after["price"] == 159000
    assert client.get(f"/public/businesses/{slug_of(client, token)}/products").json() == []


def test_an_explicit_ya_in_the_active_column_does_reactivate(client, token):
    product = create(client, token, {**ROK, "is_active": False})
    upload_csv(client, token, "nama,kategori,gender,harga,warna,ukuran,stok,aktif\nRok Plisket,rok,wanita,149000,hitam,M,2,ya\n")
    assert client.get(f"/products/{product['id']}", headers=auth(token)).json()["is_active"] is True


def test_a_new_product_from_a_file_without_the_column_is_active(client, token):
    upload_csv(client, token, CSV_HEADER + "Baru,baju,pria,1000,,,putih,M,1\n")
    assert client.get("/products", headers=auth(token)).json()[0]["is_active"] is True


def test_the_slug_stays_when_only_other_fields_are_edited_and_changes_on_a_rename(client, token):
    product = create(client, token)
    original = product["slug"]
    body = {k: product[k] for k in ("name", "category", "gender", "price", "description", "is_active")}
    body["variants"] = [{k: v[k] for k in ("color", "size", "stock")} for v in product["variants"]]
    edited = client.put(f"/products/{product['id']}", json={**body, "price": 159000}, headers=auth(token)).json()
    assert edited["slug"] == original and edited["price"] == 159000
    renamed = client.put(f"/products/{product['id']}", json={**body, "name": "Rok Lipit"}, headers=auth(token)).json()
    assert renamed["slug"] != original and renamed["slug"].startswith("rok-lipit")
