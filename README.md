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

Dengan stack berjalan dan key terisi, eval membuat Business baru di setiap run (dihapus sesudahnya, jadi data Toko Demo dan run sebelumnya tidak ikut terhitung), mengunggah 5 berkas Knowledge dari `backend/evals/knowledge/` (FAQ Toko Demo plus 4 berkas pengecoh, sekitar 6× `TOP_K` chunk), lalu menanyakan 56 pertanyaan lewat `POST /conversations/messages`:

```powershell
cd backend
uv run python evals/run_eval.py --label <nama-langkah> --write     # split dev, untuk menyetel
uv run python evals/run_eval.py --split holdout --label akhir --write   # hold-out: jalankan SEKALI, di akhir
```

Dataset (`backend/evals/toko_demo_questions.json`) terbagi dalam kategori: faktual, informal/typo, inferensi, negasi, multi-fakta, bahasa Inggris, percakapan multi-giliran, dan tiga jenis jebakan (biasa, "hampir bisa disimpulkan", Inggris). Sekitar sepertiganya hold-out. Test offline (`tests/test_eval_dataset.py`) memastikan bukti tiap pertanyaan ada di Knowledge dan setiap jebakan benar-benar tidak terjawab oleh Knowledge.

Beberapa metrik dilaporkan bersamaan karena masing-masing bisa "dicurangi" sendirian: akurasi pada pertanyaan yang bisa dijawab, pertanyaan sah yang ditolak, jebakan yang ditolak dan tercatat, error model, jawaban yang sebenarnya penolakan, dan recall@k (apakah chunk berisi bukti sampai ke grader). Bot yang selalu menjawab "tidak tahu" lolos jebakan tapi gagal akurasi.

Skor setiap langkah perbaikan ada di [docs/eval-history.md](docs/eval-history.md), dan rincian run terakhir per pertanyaan di [docs/eval-results.md](docs/eval-results.md). Selisih satu pertanyaan antar run masih termasuk noise (model dijalankan dengan temperatur 0,2), jadi tiap baseline dijalankan dua kali. Waktu sampai token pertama sangat bergantung pada beban API free tier: pada Knowledge yang sama median-nya pernah 4,5 dan 16,3 detik.

Embedding bisa disimpan di disk selama pengembangan (`EMBEDDING_CACHE_DIR`, sudah diatur di `docker-compose.yml` ke `.cache/embeddings`) agar run berulang tidak menghabiskan rate limit.

## Test backend

Butuh database dari compose sedang berjalan (`docker compose up -d db`).

```powershell
cd backend
uv run pytest
```

Test membuat database `chatbot_test` sendiri. Semua assertion isolasi dijalankan sebagai role `app_user` (non-superuser), bukan role owner.
