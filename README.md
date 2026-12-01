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

## Katalog Product

Landing page Toko Demo (`http://localhost:3000`) membaca katalog dari API publik `GET /public/businesses/toko-demo/products` (tanpa login, hanya Product aktif). Admin mengelola katalog di dashboard, halaman **Product**: tambah dan ubah Product beserta Variant-nya, hapus, atau impor dari CSV. Seed mengisi Toko Demo dengan 17 Product dan 70 Variant dari `backend/app/seed_data/toko_demo_products.csv`, lewat jalur impor yang sama dengan yang dipakai Admin.

- **Variant** adalah kombinasi warna dan ukuran dengan stoknya sendiri. Warna disimpan huruf kecil dan ukuran huruf besar ("hitam", "M", "ALL SIZE"), supaya pencarian tidak bergantung pada ejaan.
- **Stok untuk Visitor hanya berupa label:** `tersedia`, `tinggal sedikit` (5 atau kurang), atau `habis`. Angka stok hanya terlihat oleh Admin, dan tidak pernah masuk ke respons publik maupun ke prompt bot.
- **Impor CSV** (templat bisa diunduh di halaman Product): satu baris per Variant, kolom `nama, kategori, gender, harga, deskripsi, gambar, warna, ukuran, stok` (nama kolom Inggris dan pemisah `,` `;` tab juga dikenali). Product dengan nama yang sama diperbarui dan seluruh Variant-nya diganti, Product lain tidak disentuh. Semua atau tidak sama sekali: kalau ada baris yang salah, tidak ada yang diimpor dan setiap masalah ditampilkan beserta nomor barisnya.
- **Bot memakai katalog lewat tool pencarian** (`search_catalog`, di graph LangGraph, berjalan paralel dengan retrieval Knowledge). Hasilnya otomatis dan sudah berupa teks jadi ("Rp179.000", "hitam M: tersedia"), jadi model hanya mengutip, tidak menghitung atau memformat. Business tanpa Product tidak membayar panggilan tambahan.
- **Product yang tidak dijual** dijawab "belum ada" (`answered=true`) dan dicatat sebagai Unanswered Question dengan alasan `product_not_found`, sebagai sinyal permintaan untuk Admin. Varian yang tidak ada (misalnya "rok hitam XL" padahal hanya S sampai L) dijawab dengan alternatif yang ada, dan tidak dicatat.

## Evaluasi RAG

Dengan stack berjalan dan key terisi, eval membuat Business baru di setiap run (dihapus sesudahnya, jadi data Toko Demo dan run sebelumnya tidak ikut terhitung), mengunggah 5 berkas Knowledge dari `backend/evals/knowledge/` (FAQ Toko Demo plus 4 berkas pengecoh, sekitar 6× `TOP_K` chunk), mengimpor katalog demo (17 Product), lalu menanyakan 87 pertanyaan (54 Knowledge, 33 katalog; hanya split yang dipilih) lewat `POST /conversations/messages`:

```powershell
cd backend
uv run python evals/run_eval.py --label <nama-langkah> --write     # split dev, untuk menyetel
uv run python evals/run_eval.py --split holdout --source knowledge --label akhir --write   # hold-out: jalankan SEKALI per sumber, di akhir
uv run python evals/run_eval.py --split holdout --source catalog --label akhir-katalog --write
```

Dataset (`backend/evals/toko_demo_questions.json`) terbagi dalam kategori: faktual, informal/typo, inferensi, negasi, multi-fakta, bahasa Inggris, percakapan multi-giliran, dan tiga jenis jebakan (biasa, "hampir bisa disimpulkan", Inggris). Pertanyaan katalog (kolom `source`) punya kategori sendiri: stok, habis, Variant yang tidak ada, filter harga/gender, bahasa Inggris, campuran dengan Knowledge, dan Product yang tidak dijual. Sekitar sepertiganya hold-out. Test offline (`tests/test_eval_dataset.py`) memastikan bukti tiap pertanyaan ada di Knowledge dan setiap jebakan benar-benar tidak terjawab oleh Knowledge; `tests/test_eval_catalog.py` menjalankan argumen pencarian yang benar untuk tiap pertanyaan katalog terhadap katalog demo, untuk membuktikan jawaban yang diharapkan memang bisa diturunkan dari hasil alat.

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

**Hasil katalog (Fase 2).** Dev: 19 sampai 20 dari 21 pertanyaan Product benar dan 4/4 Product tidak dijual dijawab dan tercatat `product_not_found` (run `catalog-2` dan `catalog-3-terms`; dua pertanyaan, C43 dan C51, berganti-ganti lolos antar run); metrik Knowledge tidak bergeser (28/28, jebakan 9/9) dan waktu sampai token pertama Knowledge tetap sekitar 8 detik, dan di satu run yang tidak dibatasi tidak terlihat tambahan waktu tunggu dari alat katalog yang berjalan paralel. Hold-out katalog (8 pertanyaan, dijalankan sekali): 7/7 dan 1/1, tetapi prompt perencana diperbaiki sesudah kegagalan dev dengan contoh yang sama dengan empat pertanyaan hold-out itu, jadi hanya 4 yang bersih (4/4); `docs/eval-results.md` kini berisi rincian run hold-out katalog itu. Satu kegagalan dev tersisa adalah label yang terlalu ketat, bukan jawaban salah. Keterbatasan yang diketahui: pertanyaan campuran katalog dan kebijakan ("rok hitam M ada? bisa diretur?") kadang hanya terjawab bagian katalognya, karena retrieval Knowledge memakai seluruh pertanyaan. Perincian, termasuk empat pertanyaan jebakan lama yang dipindahkan dan konflik data FAQ vs katalog yang ditemukan eval, ada di [docs/eval-history.md](docs/eval-history.md).

Embedding bisa disimpan di disk selama pengembangan (`EMBEDDING_CACHE_DIR`, sudah diatur di `docker-compose.yml` ke `.cache/embeddings`) agar run berulang tidak menghabiskan rate limit.

## Test backend

Butuh database dari compose sedang berjalan (`docker compose up -d db`).

```powershell
cd backend
uv run pytest
```

Test membuat database `chatbot_test` sendiri. Semua assertion isolasi dijalankan sebagai role `app_user` (non-superuser), bukan role owner.
