import io

import pytest
from docx import Document
from sqlalchemy import text

from app.ai import models
from app.routers import knowledge as knowledge_router

from .test_auth_api import auth, signup

FAQ = (
    "Pengiriman memakai JNE dan J&T. Ongkos kirim dihitung dari berat paket.\n\n"
    "Pengembalian barang bisa dilakukan dalam 7 hari setelah barang diterima, "
    "selama label masih terpasang.\n\n"
    "Pembayaran lewat transfer bank, QRIS, atau COD untuk wilayah Jabodetabek."
)

def make_pdf(text_on_page: str) -> bytes:
    """Build a valid one-page PDF (with a real xref table) containing `text_on_page`."""
    stream = f"BT /F1 12 Tf 20 50 Td ({text_on_page}) Tj ET".encode()
    objects = [
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 100]/Contents 4 0 R"
        b"/Resources<</Font<</F1 5 0 R>>>>>>",
        b"<</Length %d>>\nstream\n" % len(stream) + stream + b"\nendstream",
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
    ]
    out = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n" % number + body + b"\nendobj\n"
    xref_at = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    out += b"".join(b"%010d 00000 n \n" % offset for offset in offsets)
    out += b"trailer<</Root 1 0 R/Size %d>>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        xref_at,
    )
    return out


def upload(client, token, filename="faq.txt", content=FAQ, content_type="text/plain"):
    data = content.encode() if isinstance(content, str) else content
    return client.post(
        "/knowledge", files={"file": (filename, data, content_type)}, headers=auth(token)
    )


def count(owner_engine, table: str) -> int:
    with owner_engine.connect() as conn:
        return conn.execute(text(f"SELECT count(*) FROM {table}")).scalar_one()


@pytest.fixture
def token(client):
    return signup(client, "Toko Satu", "satu@example.com").json()["access_token"]


def test_upload_list_and_delete(client, fake_models, owner_engine, token):
    res = upload(client, token)
    assert res.status_code == 201
    body = res.json()
    assert body["filename"] == "faq.txt"
    assert body["chunk_count"] >= 1
    assert count(owner_engine, "knowledge_chunk") == body["chunk_count"]

    listing = client.get("/knowledge", headers=auth(token)).json()
    assert [k["id"] for k in listing] == [body["id"]]

    # Deleting as app_user with RLS on must also remove the chunks (ON DELETE CASCADE).
    assert client.delete(f"/knowledge/{body['id']}", headers=auth(token)).status_code == 204
    assert client.get("/knowledge", headers=auth(token)).json() == []
    assert count(owner_engine, "knowledge_chunk") == 0


def test_long_text_is_split_into_several_chunks(client, fake_models, token):
    long_text = "\n\n".join(f"Paragraf nomor {i}. " + "kata " * 60 for i in range(12))
    assert upload(client, token, content=long_text).json()["chunk_count"] > 1


def test_docx_and_pdf_text_are_extracted(client, fake_models, owner_engine, token):
    buffer = io.BytesIO()
    document = Document()
    document.add_paragraph("Jam operasional toko pukul sembilan sampai lima.")
    document.save(buffer)
    assert upload(client, token, "jam.docx", buffer.getvalue()).status_code == 201
    assert upload(client, token, "halo.pdf", make_pdf("Halo dari PDF"), "application/pdf").status_code == 201
    with owner_engine.connect() as conn:
        contents = " ".join(conn.execute(text("SELECT content FROM knowledge_chunk")).scalars())
    assert "Jam operasional" in contents
    assert "Halo dari PDF" in contents


def test_rejects_unsupported_empty_and_oversized_files(client, fake_models, monkeypatch, token):
    assert upload(client, token, "gambar.png", b"\x89PNG", "image/png").status_code == 415
    assert upload(client, token, "kosong.txt", "   \n  ").status_code == 422
    assert upload(client, token, "rusak.pdf", b"bukan pdf", "application/pdf").status_code == 422
    monkeypatch.setattr(knowledge_router, "MAX_UPLOAD_BYTES", 10)
    assert upload(client, token, content="x" * 11).status_code == 413


def test_model_failure_returns_502_and_stores_nothing(client, monkeypatch, owner_engine, token):
    class Broken:
        def embed_documents(self, texts):
            raise ConnectionError("provider down")

    monkeypatch.setattr(models, "get_embeddings", lambda: Broken())
    res = upload(client, token)
    assert res.status_code == 502
    assert "provider down" not in res.text  # provider details must not leak to the client
    assert count(owner_engine, "knowledge") == 0
    assert count(owner_engine, "knowledge_chunk") == 0


def test_embedding_dimension_mismatch_is_rejected(client, monkeypatch, owner_engine, token):
    class WrongSize:
        def embed_documents(self, texts):
            return [[0.1] * 8 for _ in texts]

    monkeypatch.setattr(models, "get_embeddings", lambda: WrongSize())
    assert upload(client, token).status_code == 502
    assert count(owner_engine, "knowledge") == 0


def test_knowledge_endpoints_require_auth(client):
    assert client.get("/knowledge").status_code == 401
    assert client.post("/knowledge", files={"file": ("a.txt", b"x", "text/plain")}).status_code == 401
    assert client.delete("/knowledge/00000000-0000-0000-0000-000000000000").status_code == 401


# --- isolation: Business B must never see or touch Business A's Knowledge ---


def _a_uploads_b_probes(client):
    token_a = signup(client, "Toko A", "a@example.com").json()["access_token"]
    token_b = signup(client, "Toko B", "b@example.com").json()["access_token"]
    knowledge_a = upload(client, token_a).json()
    return token_a, token_b, knowledge_a


def _assert_b_is_locked_out(client, token_a, token_b, knowledge_a):
    assert client.get("/knowledge", headers=auth(token_b)).json() == []
    assert client.delete(f"/knowledge/{knowledge_a['id']}", headers=auth(token_b)).status_code == 404
    # A's Knowledge survived B's delete attempt.
    assert [k["id"] for k in client.get("/knowledge", headers=auth(token_a)).json()] == [
        knowledge_a["id"]
    ]


def test_knowledge_is_isolated_between_businesses_with_rls(client, fake_models):
    _assert_b_is_locked_out(client, *_a_uploads_b_probes(client))


def test_knowledge_is_isolated_by_application_filter_without_rls(client, fake_models, rls_bypassed):
    _assert_b_is_locked_out(client, *_a_uploads_b_probes(client))
