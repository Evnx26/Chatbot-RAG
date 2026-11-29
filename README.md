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

### Hasil terakhir

Model chat `nvidia/nemotron-3-ultra-550b-a55b`, embedding `nvidia/nemotron-3.5-embed-8b`, Knowledge 23 chunk.

| Metrik | Dev (41 pertanyaan) | Hold-out (17 pertanyaan, dijalankan sekali) |
|---|---|---|
| Akurasi pertanyaan yang bisa dijawab | 100% (28/28) | 100% (11/11) |
| Pertanyaan sah yang ditolak | 0% | 0% |
| Jebakan ditolak dan tercatat sebagai Unanswered Question | 100% (13/13) | 100% (6/6) |
| Recall@4 (chunk bukti sampai ke grader) | 100% | 100% |
| Bukti di peringkat 1 / MRR | 89–93% / 0,94–0,96 | 91% / 0,955 |
| Penolakan Inggris ditulis dalam bahasa Inggris (definisi lama) | 2/2 | 0/1 (lihat catatan) |

Hal yang perlu dibaca bersama angka itu:

- **Hold-out sejalan dengan dev**, jadi 100% di dev bukan sekadar hasil menyetel ke set itu. Tapi sampelnya kecil (11 dan 6 pertanyaan), jadi selisih satu pertanyaan sudah 9 sampai 17 poin persentase.
- **Penolakan Inggris 0/1 di hold-out:** panggilan LLM yang menulis penolakan kena rate limit, sehingga teks cadangan berbahasa Indonesia yang dipakai. Perilakunya benar (tidak ada error, dan pertanyaan tetap tercatat), tetapi di bawah throttling Visitor berbahasa Inggris menerima penolakan berbahasa Indonesia. **Setelah run itu**, teks cadangan dijadikan dwibahasa (Indonesia dan Inggris), dan metriknya diganti menjadi "terbaca dalam bahasa Inggris". Perubahan ini dibuat setelah hold-out dan sengaja tidak dijalankan ulang di sana; hanya diperiksa pada empat pertanyaan dev (2/2 penolakan Inggris terbaca) dan lewat test unit untuk jalur cadangannya.
- **Rate limit API free tier** membuat 18–22% pertanyaan harus diulang otomatis pada run terakhir (dilaporkan di `docs/eval-results.md`). Dua run lain di riwayat ditandai tercemar dan skornya tidak dipakai. Waktu sampai token pertama di run itu 7 sampai 9 detik; saat API longgar sebelumnya 3,5 sampai 5 detik.
- Dataset punya satu pertanyaan inferensi yang kadang gagal antar run (A07, "COD ke luar Jawa?"). Di run terakhir lolos.
- Tiga perubahan yang diusulkan review dicoba dan **ditolak** karena datanya tidak mendukung (kondensasi tiap giliran, chunking per heading, dan hybrid search tidak dikerjakan karena recall sudah 100%). Alasan lengkapnya ada di [docs/eval-history.md](docs/eval-history.md).

Embedding bisa disimpan di disk selama pengembangan (`EMBEDDING_CACHE_DIR`, sudah diatur di `docker-compose.yml` ke `.cache/embeddings`) agar run berulang tidak menghabiskan rate limit.

## Test backend

Butuh database dari compose sedang berjalan (`docker compose up -d db`).

```powershell
cd backend
uv run pytest
```

Test membuat database `chatbot_test` sendiri. Semua assertion isolasi dijalankan sebagai role `app_user` (non-superuser), bukan role owner.
