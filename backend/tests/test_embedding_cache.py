import pytest

from app.ai import models
from app.config import EMBEDDING_DIM, get_settings

from .fakes import hashed_vector


class CountingEmbeddings:
    """Asymmetric like real retrieval models: a query and a passage with the same text get
    different vectors, so serving the wrong one from the cache would be visible."""

    def __init__(self):
        self.document_calls: list[list[str]] = []
        self.query_calls: list[str] = []

    def embed_documents(self, texts):
        self.document_calls.append(list(texts))
        return [hashed_vector("passage " + t) for t in texts]

    def embed_query(self, text):
        self.query_calls.append(text)
        return hashed_vector("query " + text)


@pytest.fixture
def provider(monkeypatch):
    fake = CountingEmbeddings()
    monkeypatch.setattr(models, "get_embeddings", lambda: fake)
    return fake


@pytest.fixture
def cache_dir(monkeypatch, tmp_path):
    monkeypatch.setenv("EMBEDDING_CACHE_DIR", str(tmp_path))
    monkeypatch.setenv("EMBEDDING_MODEL", "model-a")
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


def close(a, b) -> bool:
    return all(abs(x - y) < 1e-6 for x, y in zip(a, b, strict=True))


def test_a_repeated_query_is_served_from_the_cache(provider, cache_dir):
    first = models.embed_query("brp ongkirnya")
    second = models.embed_query("brp ongkirnya")
    assert provider.query_calls == ["brp ongkirnya"]  # the provider was asked once
    assert close(first, second)
    assert len(second) == EMBEDDING_DIM


def test_passage_and_query_vectors_are_cached_separately(provider, cache_dir):
    passage = models.embed_documents(["retur 7 hari"])[0]
    query = models.embed_query("retur 7 hari")  # same text, different kind
    assert provider.query_calls == ["retur 7 hari"]
    assert not close(passage, query)
    # And each kind still comes from its own cache entry afterwards.
    assert close(models.embed_documents(["retur 7 hari"])[0], passage)
    assert close(models.embed_query("retur 7 hari"), query)
    assert len(provider.document_calls) == 1
    assert len(provider.query_calls) == 1


def test_a_different_model_does_not_reuse_cached_vectors(provider, cache_dir, monkeypatch):
    models.embed_query("halo")
    monkeypatch.setenv("EMBEDDING_MODEL", "model-b")
    get_settings.cache_clear()
    models.embed_query("halo")
    assert provider.query_calls == ["halo", "halo"]


def test_only_missing_texts_are_sent_to_the_provider_and_order_is_kept(provider, cache_dir):
    models.embed_documents(["satu", "tiga"])
    result = models.embed_documents(["satu", "dua", "tiga"])
    assert provider.document_calls == [["satu", "tiga"], ["dua"]]
    assert close(result[1], hashed_vector("passage dua"))
    assert close(result[0], hashed_vector("passage satu"))
    assert close(result[2], hashed_vector("passage tiga"))


def test_without_a_cache_dir_nothing_is_cached(provider, monkeypatch, tmp_path):
    monkeypatch.delenv("EMBEDDING_CACHE_DIR", raising=False)
    get_settings.cache_clear()
    try:
        models.embed_query("halo")
        models.embed_query("halo")
    finally:
        get_settings.cache_clear()
    assert provider.query_calls == ["halo", "halo"]
    assert list(tmp_path.iterdir()) == []


def test_a_corrupt_cache_file_is_ignored_and_recomputed(provider, cache_dir):
    models.embed_query("halo")
    (entry,) = cache_dir.glob("*.f32")
    entry.write_bytes(b"not a vector")
    assert close(models.embed_query("halo"), hashed_vector("query halo"))
    assert provider.query_calls == ["halo", "halo"]
    assert len(entry.read_bytes()) == EMBEDDING_DIM * 4  # repaired
