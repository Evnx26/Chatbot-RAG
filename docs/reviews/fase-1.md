# Code Review Fase 1

Tanggal: 2026-11-24. Titik pembanding: `1787c31...a2ae10f` (commit "Add Phase 1: Knowledge ingestion and RAG chat"). Review dua sumbu: **Standards** (Claude.md, GLOSSARY.md, ADR 0001-0004, `frontend/AGENTS.md`) dan **Spec** (Fase 1 di `docs/PHASES.md`), plus diagnosis kualitas RAG dari hasil eval di `docs/eval-results.md`.

Hasil test saat review: `uv run pytest` 70 passed. Saran RAG di bawah **belum** diuji ke eval (butuh panggilan API NVIDIA yang ada rate limit-nya). Setiap perubahan prompt wajib diukur ulang dengan eval penuh.

## Diagnosis RAG

### Temuan utama: retrieval belum benar-benar teruji

`toko_demo_faq.md` terpotong jadi **4 chunk** (CHUNK_SIZE 800), sedangkan `TOP_K = 4` (`backend/app/rag/graph.py:18`). Jadi setiap pertanyaan selalu mengambil **seluruh FAQ**, dan `MAX_DISTANCE = 0.92` hampir tidak menyaring apa pun.

Akibatnya:
- Semua kegagalan sekarang (A07, dan sebelumnya A02 dan A12) terjadi di **grader**. Jawabannya selalu ada di konteks.
- Masalah bahasa informal dan typo (A01, jarak 0,86) belum benar-benar teruji. Masalah ini akan muncul lagi begitu Knowledge sebuah Business lebih besar dari 4 chunk.

## Usulan perbaikan RAG

Kerjakan berurutan. Setiap langkah diukur dengan eval sebelum lanjut ke langkah berikutnya, dan satu langkah sebaiknya jadi satu commit, supaya kalau skor turun jelas penyebabnya.

| # | Langkah | Memperbaiki | Ukuran berhasil |
|---|---|---|---|
| R0 | Perbaiki eval dulu: Business baru per run, Knowledge pengecoh, kategori baru, set hold-out, cache embedding | Eval yang belum menguji retrieval dan metrik yang tercemar run lama | Baseline baru tercatat sebelum prompt diubah |
| R1 | Ubah kriteria grader: kesimpulan dari aturan tertulis = YA, kesimpulan dari ketiadaan info = TIDAK | A07, A02, A12 (inferensi, hitungan, negasi) | Answerable 21/21, jebakan tetap 10/10 |
| R2 | Normalisasi pertanyaan sebelum embedding (selalu, bukan hanya saat ada riwayat) | Bahasa informal, singkatan, typo (A01) | Recall@4 naik pada set dengan Knowledge pengecoh |
| R3 | Chunking per heading Markdown + judul bagian di awal chunk | Chunk yang melintasi bagian; kata kunci yang tidak muncul di Knowledge ("ekspedisi" vs "Pengiriman") | Recall@4 naik, jarak chunk benar turun |
| R4 | Hybrid search (full-text Postgres + vector, digabung dengan RRF) | Istilah persis yang lemah di embedding (nama ekspedisi, nama produk, angka) | Recall@4 naik tanpa menambah jebakan yang lolos |
| R5 (opsional) | Gabungkan grader + penjawab jadi satu panggilan dengan tanda `[TIDAK_TAHU]` | Latensi 4,6 detik; penolakan oleh penjawab yang tidak tercatat | Waktu sampai token pertama turun, skor tidak turun |

Catatan per langkah:

- **R0 dulu, sebelum menyentuh prompt.** Dengan 21 soal, 95% dan 100% hanya beda satu soal, jadi mudah overfit ke set ini. Tambahkan metrik retrieval sendiri: untuk tiap soal answerable, catat apakah chunk yang memuat jawabannya ada di top-k (recall@k). Tanpa metrik ini, R2 sampai R4 tidak bisa diukur.
- **R1 detailnya ada di Prioritas 1 no. 1 di bawah.** Langkah inilah yang paling berpengaruh pada skor sekarang.
- **R2** bisa digabung dengan node `condense` yang sudah ada, supaya tetap satu panggilan LLM: "ubah jadi pertanyaan mandiri berbahasa baku".
- **R3:** setelah chunking diubah, kalibrasi ulang `MAX_DISTANCE` dengan `evals/calibrate_distance.py`, dan upload ulang Knowledge Toko Demo.
- **R4** butuh kolom `tsvector` baru dan migrasi. Filter `business_id` wajib ada di kedua jalur pencarian (ADR 0001). Kerjakan hanya kalau R2 dan R3 belum cukup.
- **R5** mengubah arsitektur graph, jadi catat sebagai ADR bila diambil.

## Prioritas 1: wajib diperbaiki

### 1. Kriteria grader terlalu literal (A07, A02, A12) — langkah R1

`GRADE_PROMPT` (`backend/app/rag/graph.py:46-50`) meminta jawaban "benar-benar tertulis". Ganti kriterianya supaya membedakan dua jenis kesimpulan:

| Jenis | Contoh | Verdict |
|---|---|---|
| Disimpulkan dari aturan yang tertulis | "COD hanya Jabodetabek" → COD ke luar Jawa tidak bisa | YA |
| Perbandingan atau hitungan sederhana | Batas 14.00, pesan jam 15.00 → dikirim hari kerja berikutnya | YA |
| Jawaban berupa negasi | "anting tidak bisa diretur" | YA |
| Disimpulkan dari ketiadaan informasi | FAQ tidak menyebut cabang Surabaya → "tidak ada cabang" | TIDAK |

Contoh arah prompt: "Jawab YA jika jawabannya tertulis ATAU bisa disimpulkan langsung dari aturan yang tertulis (termasuk jawaban 'tidak bisa' dan perbandingan waktu atau wilayah). Jawab TIDAK jika informasinya tidak disebut sama sekali. Jangan menyimpulkan sesuatu tidak ada hanya karena tidak disebut."

**Selesai kalau:** eval penuh tetap 10/10 jebakan ditolak (risiko terbesar ada di T03 "cabang Surabaya" dan T10 "ongkir Makassar"), dan A07 terjawab.

Alternatif yang lebih besar adalah langkah R5: gabungkan grader dan penjawab jadi satu panggilan. Model menjawab, atau membalas tanda khusus seperti `[TIDAK_TAHU]`, dan beberapa token pertama ditahan dulu sebelum di-stream. Ini juga memangkas waktu sampai token pertama (sekarang 4,6 detik), karena dua panggilan LLM berurutan jadi satu.

### 2. Istilah _Avoid_ GLOSSARY

- **Visitor (_Avoid_: pelanggan):** prompt di `backend/app/rag/graph.py:33,37,47,61` dan label riwayat `'Pelanggan'` di `graph.py:84`. Kata "asisten toko" (`graph.py:32`) memakai "toko", yang ada di _Avoid_ untuk Business.
- **Unanswered Question (_Avoid_: fallback):** node `fallback`, `FALLBACK_MESSAGE`, dan route-nya di `graph.py:26,147-167`, plus komentar di `backend/app/rag/chat.py:172`.
- **Conversation (_Avoid_: Chat):** `POST /chat` (`backend/app/routers/chat.py:15`), `ChatRequest` (`backend/app/schemas.py:56`), `chat_graph`, `ChatState`, dan modul `rag/chat.py` serta `routers/chat.py`. Ini borderline karena "chat" sebagian dipakai sebagai kata kerja. Putuskan dengan user apakah endpoint-nya diganti, misalnya menjadi `POST /conversations/messages`.
- **Visitor (_Avoid_: User):** `message.role = 'user'` (`backend/app/rag/chat.py:77`, constraint `ck_message_role` di migrasi 0002). Pertimbangkan `visitor`/`bot`, dan jadikan enum (lihat Prioritas 3).

Mengganti nama di prompt mengubah perilaku model, jadi jalankan ulang eval setelahnya.

### 3. Data eval mengotori Toko Demo

`evals/run_eval.py` login sebagai Admin Toko Demo. Setiap run menambah 31 Conversation dan 10 Unanswered Question ke Business demo, dan ini akan merusak daftar serta analitik di Fase 5.

Perbaikan: eval membuat Business sendiri lewat signup, misalnya dengan email acak per run, dan tidak menyentuh Toko Demo.

### 4. Metrik `trap_logged` tidak dibatasi per run

`run_eval.py:121,128` mencocokkan teks pertanyaan dengan **semua** Unanswered Question yang pernah tercatat, jadi run sebelumnya ikut menyumbang angka 100%. Perbaikan nomor 3 (Business baru per run) otomatis menyelesaikan ini. Kalau tidak, filter berdasarkan waktu mulai run atau `conversation_id`.

### 5. Unanswered Question bisa tidak tercatat

Saat ini Unanswered Question hanya dicatat di jalur penolakan grader atau batas jarak (`backend/app/rag/chat.py:94,170`).
- Kalau penjawab sendiri yang menolak dengan kata-katanya ("maaf, saya tidak tahu…"), tercatat `answered=True` dan tidak ada yang masuk ke Unanswered Question.
- Kalau model error, hanya pesan Visitor yang tersimpan, tanpa balasan dan tanpa jejak.

Minimal, catat pertanyaan yang gagal karena error model (dengan penanda alasan), supaya Admin tetap melihatnya. Untuk penolakan oleh penjawab, alternatif satu-panggilan di Prioritas 1 no. 1 sekaligus menyelesaikannya.

## Prioritas 2: sebaiknya diperbaiki

1. **Langkah R0, R2, R3, dan R4** dari bagian "Usulan perbaikan RAG" di atas. R0 (perbaikan eval) sebaiknya dikerjakan bersamaan dengan Prioritas 1 no. 3 dan 4, karena menyentuh file yang sama.
   - **R2, normalisasi:** `condense` (`graph.py:100-108`) hanya menulis ulang pertanyaan kalau ada riwayat. Selalu ubah pertanyaan ke bahasa baku dulu (brp → berapa, klo → kalau).
   - **R3, chunking:** sekarang chunk melintasi batas bagian (chunk 1 mencampur akhir Pengiriman dengan Pembayaran).
   - **R0, eval:** tambahkan Knowledge pengecoh, kategori pertanyaan bahasa Inggris, inferensi, negasi, dan jebakan yang "hampir bisa disimpulkan", set hold-out, serta cache embedding (gotcha di Claude.md).
2. **Jawaban "tidak tahu" mengikuti bahasa Visitor.** `FALLBACK_MESSAGE` (`graph.py:26`) adalah teks bahasa Indonesia yang tetap. Pakai versi per bahasa, atau biarkan model menulisnya.
3. **DOCX kehilangan tabel.** `backend/app/knowledge/extract.py:26` hanya membaca `paragraphs`, padahal panduan ukuran biasanya berbentuk tabel. Baca juga `document.tables`.
4. **TXT bukan UTF-8 rusak diam-diam** (`errors="replace"`, `extract.py:28`). Tolak dengan pesan jelas, atau coba dekode sebagai cp1252/latin-1.
5. **PDF hasil scan** ditolak dengan 422. Wajar tanpa OCR, tapi tulis di README atau di UI.
6. **Migrasi 0002 mengimpor `EMBEDDING_DIM`** dari `app.config` (baris 13, 69). Hardcode `4096` di migrasi, supaya riwayat migrasi tidak berubah diam-diam kalau konstanta itu diganti (ADR 0004: ganti model berarti migrasi baru).
7. **`docs/eval-results.md` berbahasa Inggris**, dan `run_eval.py --write` menghasilkannya dalam bahasa Inggris. Dokumen seharusnya berbahasa Indonesia (Claude.md).
8. **`scripts/probe_models.py`** memanggil SDK NVIDIA langsung. Boleh dibiarkan sebagai alat dev, tapi beri komentar bahwa ini pengecualian. Hapus saran `halfvec` yang bertentangan dengan ADR 0004.

## Prioritas 3: code smell (opsional, tanya user dulu)

- **Duplicated Code:**
  - `strip_think` (`graph.py:64-70`) dan `ThinkFilter` (`rag/chat.py:109`) melakukan hal yang sama.
  - `business_scope` mengulang sebagian besar `business_session` (`backend/app/db.py:43-60`).
  - Kolom `id`, `business_id`, dan `created_at` diulang di 5 model di `models.py`.
  - `embed_documents` dan `embed_query` punya blok try/except yang sama (`backend/app/ai/models.py:86-101`).
- **Primitive Obsession / Data Clumps:** `history: list[tuple[str, str]]` dengan string `"user"`/`"assistant"` tersebar di `chat.py`, `graph.py`, dan DB. Buat tipe `Role` kecil.
- **Mysterious Name:** `final: dict` di `rag/chat.py` menyimpan state akhir graph.

## Catatan untuk fase berikutnya (jangan dikerjakan sekarang)

- Tawaran "hubungkan dengan admin" belum ditindaklanjuti. Jawaban "ya" dari Visitor akan masuk RAG lagi dan tercatat sebagai Unanswered Question. Tawaran kontak memang bagian Fase 4, jadi selesaikan di sana.
- Conversation belum punya penanda asal (Visitor dari widget, Admin, atau eval). Ini dibutuhkan di Fase 3 (Visitor ID) dan Fase 5 (analitik).
- `GET /unanswered-questions` sebenarnya item Fase 5. Boleh dipertahankan karena dipakai eval.

## Yang sudah benar

- Semua query dan vector search memfilter `business_id` secara eksplisit, dan `retrieval.py` juga join lewat `business_id`.
- Migrasi 0002 meng-ENABLE dan FORCE RLS di kelima tabel baru dengan grant minimum.
- Endpoint knowledge, chat, dan unanswered punya test isolasi, baik dengan RLS aktif maupun di-bypass.
- Di dalam `app/`, hanya `app/ai/models.py` yang menyentuh SDK provider, dan test memakai fake.
- SSE benar-benar streaming per token.
- Hapus Knowledge ikut menghapus chunk-nya (lewat FK `ON DELETE CASCADE`, ada test-nya).
- Batas ukuran file 5 MB dicek di frontend maupun backend.
- Skor eval tercatat di README.
