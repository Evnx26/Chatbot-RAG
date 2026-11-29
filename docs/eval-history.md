# Riwayat eval

Satu baris per run, supaya perubahan skor bisa dikaitkan ke langkah yang menyebabkannya. Run dev boleh berulang; run hold-out hanya sekali, di akhir.

## Keputusan per langkah

- **baseline-1, baseline-2:** 93% dan 96%. Selisih satu pertanyaan antar run (A07 berpindah) adalah noise.
- **R1, kriteria grader saja:** 93%, tidak ada perbaikan. A02 dan I03 (perbandingan jam dan angka) tetap ditolak.
- **R1, kriteria plus tiga contoh umum di prompt:** 100% di dua run, jebakan tetap 12/12. **Diambil.**
- **Penggantian kata Avoid di prompt:** 100% di dua run. **Diambil.**
- **R2, kondensasi pertanyaan di setiap giliran:** MRR 0,938 menjadi 0,958 dan 0,946 (selisih antar run hampir sebesar keuntungannya), recall tetap 100%, jawaban tidak berubah, A01 naik dari peringkat 4 ke 2 tetapi D01 turun ke 2. Harganya satu panggilan LLM tambahan per giliran dan TTFT median 3,7 menjadi 4,6 sampai 5,0 detik. **Ditolak.** Kondensasi tetap hanya untuk pertanyaan lanjutan. Tinjau lagi bila Knowledge membesar sampai recall@k turun.
- **R3, chunking per heading dengan judul bagian di tiap chunk (35 chunk, bukan 23):** dua run, tetapi **skor jawabannya tidak valid**. 27 pertanyaan gagal karena `429 Too Many Requests` yang menghabiskan seluruh backoff (error tersebar acak di semua kategori), jadi akurasi 57–61%, jebakan 75%, dan TTFT 8,8–10 detik di baris r3 tidak boleh dibandingkan dengan run lain. Metrik retrieval dihitung lokal dan tetap sah: MRR 0,938 menjadi 0,952, tetapi **A01 ("pake ekspedisi apa aja kak?") turun dari peringkat 4 ke 6**, keluar dari top-4, sehingga recall turun dari 100% ke 96% (27/28), sedangkan A11 naik dari peringkat 2 ke 1. Satu pertanyaan jatuh keluar dari yang dilihat grader lebih berat daripada satu pertanyaan naik dari peringkat 2 ke 1, dan judul bagian tidak menolong kasus yang menjadi sasarannya. **Ditolak**, kode dikembalikan. R4 (hybrid search) tidak dikerjakan: recall sudah 100% di baseline sehingga tidak ada kekurangan yang perlu ditutup.
- **Penolakan mengikuti bahasa Visitor** (satu panggilan LLM pendek hanya di jalur penolakan, teks Indonesia statis sebagai cadangan): dua run pertama (decline-lang-1/2) tercemar 429 (37% error) dan skornya tidak sah, tetapi jebakan Inggris yang sempat dijawab sudah ditolak dalam bahasa Inggris. Runner lalu diubah agar mengulang pertanyaan yang gagal karena error provider dan melaporkan jumlah ulangannya. Run bersih (decline-lang-3, jeda 4 detik): akurasi 100% (28/28), jebakan 13/13 dan tercatat 13/13, penolakan Inggris ditulis dalam bahasa Inggris 2/2, error 0 setelah diulang (9 dari 41 pertanyaan harus diulang). Dataset bertambah dua jebakan Inggris (TE02 di dev, TE03 di hold-out). TTFT 8,8 detik tidak sebanding dengan run sebelumnya karena API sedang lambat. **Diambil.**
- **Hold-out (holdout-final, dijalankan sekali):** akurasi 100% (11/11), jebakan 6/6 dan tercatat 6/6, recall 100%, MRR 0,955. Satu metrik meleset: penolakan Inggris 0/1, karena panggilan perumusan kena rate limit dan teks cadangan Indonesia yang dipakai.
- **Teks cadangan penolakan dwibahasa (setelah hold-out):** cadangan sekarang memuat Indonesia dan Inggris, dan metrik bahasa diganti menjadi "terbaca dalam bahasa Inggris" (teks campuran dihitung terbaca). Dibuat setelah hold-out dan tidak dijalankan ulang di sana, supaya hasilnya tetap bersih. Diperiksa pada empat pertanyaan dev (bilingual-check, tidak ditulis ke riwayat): penolakan Inggris terbaca 2/2, error 0. **Diambil.**

## Semua run

| Tanggal | Label | Split | Akurasi | Ditolak (bisa dijawab) | Jebakan ditolak | Tercatat | Recall@k | Error | TTFT median | MRR |
|---|---|---|---|---|---|---|---|---|---|---|
| 2026-11-25 | baseline-1 | dev | 93% (26/28) | 7% (2/28) | 100% (12/12) | 100% (12/12) | 100% (28/28) | 0% (0/40) | 16.3 detik |
| 2026-11-25 | baseline-2 | dev | 96% (27/28) | 4% (1/28) | 100% (12/12) | 100% (12/12) | 100% (28/28) | 0% (0/40) | 4.5 detik |
| 2026-11-25 | r1-grader-1 | dev | 93% (26/28) | 7% (2/28) | 100% (12/12) | 100% (12/12) | 100% (28/28) | 0% (0/40) | 4.3 detik |
| 2026-11-25 | r1b-examples-1 | dev | 100% (28/28) | 0% (0/28) | 100% (12/12) | 100% (12/12) | 100% (28/28) | 0% (0/40) | 4.1 detik |
| 2026-11-25 | r1b-examples-2 | dev | 100% (28/28) | 0% (0/28) | 100% (12/12) | 100% (12/12) | 100% (28/28) | 0% (0/40) | 4.1 detik |
| 2026-11-26 | wording-1 | dev | 100% (28/28) | 0% (0/28) | 100% (12/12) | 100% (12/12) | 100% (28/28) | 0% (0/40) | 3.5 detik |
| 2026-11-26 | wording-2 | dev | 100% (28/28) | 0% (0/28) | 100% (12/12) | 100% (12/12) | 100% (28/28) | 0% (0/40) | 3.6 detik |
| 2026-11-26 | mrr-baseline | dev | 100% (28/28) | 0% (0/28) | 100% (12/12) | 100% (12/12) | 100% (28/28) | 0% (0/40) | 3.7 detik | 0.938 |
| 2026-11-29 | r2-condense-1 | dev | 100% (28/28) | 0% (0/28) | 100% (12/12) | 100% (12/12) | 100% (28/28) | 0% (0/40) | 5.0 detik | 0.958 |
| 2026-11-29 | r2-condense-2 | dev | 100% (28/28) | 0% (0/28) | 100% (12/12) | 100% (12/12) | 100% (28/28) | 0% (0/40) | 4.6 detik | 0.946 |
| 2026-11-29 | r3-headings-1 | dev | 61% (17/28) | 4% (1/28) | 75% (9/12) | 75% (9/12) | 96% (27/28) | 32% (13/40) ⚠ tercemar | 8.8 detik | 0.952 |
| 2026-11-29 | r3-headings-2 | dev | 57% (16/28) | 4% (1/28) | 75% (9/12) | 75% (9/12) | 96% (27/28) | 35% (14/40) ⚠ tercemar | 10.0 detik | 0.952 |
| 2026-11-29 | decline-lang-1 | dev | 61% (17/28) | 0% (0/28) | 69% (9/13) | 69% (9/13) | 100% (28/28) | 37% (15/41) ⚠ tercemar | 10.9 detik | 0.920 |
| 2026-11-29 | decline-lang-2 | dev | 54% (15/28) | 0% (0/28) | 85% (11/13) | 85% (11/13) | 100% (27/27) | 37% (15/41) ⚠ tercemar | 14.2 detik | 0.917 |
| 2026-11-29 | decline-lang-3 | dev | 100% (28/28) | 0% (0/28) | 100% (13/13) | 100% (13/13) | 100% (27/27) | 0% (0/41) | 8.8 detik | 0.935 |
| 2026-11-29 | holdout-final | holdout | 100% (11/11) | 0% (0/11) | 100% (6/6) | 100% (6/6) | 100% (11/11) | 0% (0/17) | 7.1 detik | 0.955 |
