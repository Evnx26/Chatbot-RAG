"""Measure NVIDIA models before committing to them. Run from backend/:

    uv run python scripts/probe_models.py                       # list what your key can use
    uv run python scripts/probe_models.py --embedding a,b --chat x,y

Embedding probe: real output size (must equal EMBEDDING_DIM in app/config.py) and a small
informal-Indonesian retrieval check. Chat probe: reasoning-token leakage, tool calling
(Phase 2 needs it), and latency. Reads NVIDIA_API_KEY from ../.env or the environment.

Exception to the single-entry rule: this is a dev tool that deliberately talks to the provider
SDK directly. Everything under app/ must go through app/ai/models.py instead (see CLAUDE.md).
"""

import argparse
import json
import math
import os
import sys
import time
import urllib.request
from pathlib import Path

from dotenv import dotenv_values

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import EMBEDDING_DIM  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
env = {**dotenv_values(ROOT / ".env"), **os.environ}
API_KEY = env.get("NVIDIA_API_KEY")
MODELS_URL = "https://integrate.api.nvidia.com/v1/models"

# Informal Indonesian queries (typos, slang) against short FAQ chunks.
CHUNKS = [
    "Pengembalian barang bisa dilakukan dalam 7 hari setelah barang diterima, selama label masih terpasang.",
    "Pengiriman memakai JNE dan J&T. Ongkos kirim dihitung dari berat paket dan kota tujuan.",
    "Pembayaran bisa lewat transfer bank, QRIS, atau COD untuk wilayah Jabodetabek.",
    "Panduan ukuran: kaos pria M lebar dada 52 cm, L lebar dada 55 cm. Rok wanita all size fit to L.",
    "Toko buka setiap hari pukul 09.00 sampai 21.00 WIB. Admin membalas chat pada jam operasional.",
]
QUERIES = [  # (query, index of the chunk that should rank first)
    ("brg bisa dibalikin gak klo ga cocok?", 0),
    ("kirim pake apa ya kak, ongkirnya brp", 1),
    ("bisa bayar cod ga", 2),
    ("ukuran L lebar dadanya berapa", 3),
    ("jam bukanya sampe jam brp", 4),
]


def list_models() -> list[str]:
    request = urllib.request.Request(MODELS_URL, headers={"Authorization": f"Bearer {API_KEY}"})
    with urllib.request.urlopen(request, timeout=30) as response:
        return sorted(m["id"] for m in json.load(response)["data"])


def cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    return dot / ((math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))) or 1.0)


def probe_embedding(model: str) -> None:
    from langchain_nvidia_ai_endpoints import NVIDIAEmbeddings

    print(f"\n[embedding] {model}")
    try:
        embedder = NVIDIAEmbeddings(model=model, api_key=API_KEY, truncate="END")
        started = time.time()
        chunk_vectors = embedder.embed_documents(CHUNKS)
        query_vectors = [embedder.embed_query(q) for q, _ in QUERIES]
    except Exception as exc:
        print(f"  FAILED: {type(exc).__name__}: {str(exc)[:200]}")
        return
    dimension = len(chunk_vectors[0])
    hits = 0
    for (query, expected), vector in zip(QUERIES, query_vectors, strict=True):
        ranking = sorted(range(len(CHUNKS)), key=lambda i: -cosine(vector, chunk_vectors[i]))
        hits += ranking[0] == expected
    best = [max(cosine(v, c) for c in chunk_vectors) for v in query_vectors]
    print(f"  dimension       : {dimension}  (EMBEDDING_DIM is set in app/config.py)")
    print(f"  retrieval top-1 : {hits}/{len(QUERIES)}")
    print(f"  best cosine sim : min {min(best):.2f}, max {max(best):.2f}  (informs MAX_DISTANCE)")
    print(f"  time            : {time.time() - started:.1f}s")
    if dimension != EMBEDDING_DIM:
        print(f"  NOTE: EMBEDDING_DIM in app/config.py is {EMBEDDING_DIM}; using this model needs a new migration (ADR 0004).")


def probe_chat(model: str) -> None:
    from langchain_core.tools import tool
    from langchain_nvidia_ai_endpoints import ChatNVIDIA

    print(f"\n[chat] {model}")
    try:
        llm = ChatNVIDIA(model=model, api_key=API_KEY, temperature=0.2, max_tokens=512)
        started = time.time()
        content, reasoning = "", ""
        for chunk in llm.stream("Jawab satu kalimat singkat: apa ibu kota Indonesia?"):
            content += str(chunk.content)
            reasoning += str(chunk.additional_kwargs.get("reasoning_content") or "")
        elapsed = time.time() - started
    except Exception as exc:
        print(f"  FAILED: {type(exc).__name__}: {str(exc)[:200]}")
        return
    print(f"  answer          : {content.strip()[:100]!r}")
    print(f"  <think> in text : {'<think>' in content or '</think>' in content}")
    print(f"  reasoning field : {bool(reasoning)}  (separate from content = safe to stream)")
    print(f"  time            : {elapsed:.1f}s")

    @tool
    def cek_stok(produk: str) -> str:
        """Cek stok sebuah produk berdasarkan namanya."""
        return "ada"

    try:
        calls = llm.bind_tools([cek_stok]).invoke("Apakah kaos hitam masih ada stoknya?").tool_calls
        print(f"  tool calling    : {'OK ' + str(calls[0]['name']) if calls else 'no tool call returned'}")
    except Exception as exc:
        print(f"  tool calling    : FAILED {type(exc).__name__}: {str(exc)[:120]}")


def main() -> None:
    if not API_KEY:
        raise SystemExit("NVIDIA_API_KEY is not set. Add it to .env (never paste it in chat).")
    parser = argparse.ArgumentParser()
    parser.add_argument("--embedding", default="", help="comma-separated embedding model ids")
    parser.add_argument("--chat", default="", help="comma-separated chat model ids")
    args = parser.parse_args()

    if not (args.embedding or args.chat):
        ids = list_models()
        print(f"{len(ids)} models available to this key:")
        print(*(f"  {i}" for i in ids), sep="\n")
        return
    for model in filter(None, args.embedding.split(",")):
        probe_embedding(model.strip())
    for model in filter(None, args.chat.split(",")):
        probe_chat(model.strip())


if __name__ == "__main__":
    main()
