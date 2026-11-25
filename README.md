# Chatbot RAG UMKM

Platform multi-tenant untuk memasang chatbot RAG di website UMKM, dengan dashboard Lead. Arah project dan istilah ada di [Claude.md](Claude.md) dan [GLOSSARY.md](GLOSSARY.md), rencana kerja di [docs/PHASES.md](docs/PHASES.md).

## Menjalankan

```powershell
Copy-Item .env.example .env   # lalu ganti semua nilai "change-me"
docker compose up -d --build
```

| Service | Alamat |
|---|---|
| Dashboard (Next.js) | http://localhost:3000 |
| API (FastAPI) | http://localhost:8000/docs |
| Postgres + pgvector | localhost:5433 |

`docker compose up` menjalankan migrasi Alembic dan seed (Super Admin dan Business "Toko Demo", kredensialnya dari `.env`). Seed idempotent, aman dijalankan berulang.

Role database `app_user` hanya dibuat saat volume Postgres pertama kali dibuat. Kalau migrasi gagal dengan pesan `Role app_user belum ada` (volume lama dari sebelum role itu ada), reset volume-nya. Ini menghapus semua data lokal:

```powershell
docker compose down -v
docker compose up -d --build
```

## Model AI (NVIDIA)

Chatbot memakai model dari [NVIDIA API Catalog](https://build.nvidia.com). Tambahkan key milik Anda ke `.env` (jangan di-commit):

```
NVIDIA_API_KEY=...
LLM_MODEL=...
EMBEDDING_MODEL=...
```

Pilih model dengan mengukurnya dulu (dimensi vektor, kualitas retrieval bahasa Indonesia, kebocoran token reasoning, dukungan tool calling):

```powershell
cd backend
uv run python scripts/probe_models.py                                   # daftar model yang bisa dipakai key Anda
uv run python scripts/probe_models.py --embedding <id>,<id> --chat <id>,<id>
```

Dimensi output model embedding harus sama dengan `EMBEDDING_DIM` di `backend/app/config.py`. Setelah mengubah `.env`, jalankan ulang `docker compose up -d`.

## Evaluasi RAG

Dengan stack berjalan dan key terisi, eval mengunggah FAQ Toko Demo lalu menanyakan 31 pertanyaan (21 bisa dijawab, 10 jebakan satu topik yang tidak ada di FAQ) lewat `POST /conversations/messages`:

```powershell
cd backend
uv run python evals/run_eval.py --write      # hasil ke docs/eval-results.md
uv run python evals/calibrate_distance.py    # membantu memilih MAX_DISTANCE di app/rag/graph.py
```

Dua metrik dilaporkan bersamaan: akurasi pada pertanyaan yang bisa dijawab, dan tingkat penolakan pada pertanyaan jebakan. Bot yang selalu menjawab "tidak tahu" lolos jebakan tapi gagal akurasi.

Hasil terakhir (chat `nvidia/nemotron-3-ultra-550b-a55b`, embedding `nvidia/nemotron-3.5-embed-8b`; rincian per pertanyaan di [docs/eval-results.md](docs/eval-results.md)):

| Metrik | Hasil |
|---|---|
| Akurasi pada pertanyaan yang bisa dijawab | 95% (20/21) |
| Pertanyaan yang bisa dijawab tapi ditolak | 5% (1/21) |
| Pertanyaan jebakan yang ditolak (tidak mengarang) | 100% (10/10) |
| Jebakan yang tercatat sebagai Unanswered Question | 100% (10/10) |
| Median waktu sampai token pertama | 4,6 detik |

Satu-satunya yang gagal, "COD bisa ke luar Jawa?", jawabannya perlu inferensi dari "COD hanya Jabodetabek". Waktu token pertama sebagian besar adalah embedding query ditambah satu panggilan grader; token berikutnya mengalir bertahap.

## Test backend

Butuh database dari compose sedang berjalan (`docker compose up -d db`).

```powershell
cd backend
uv run pytest
```

Test membuat database `chatbot_test` sendiri. Semua assertion isolasi dijalankan sebagai role `app_user` (non-superuser), bukan role owner.
