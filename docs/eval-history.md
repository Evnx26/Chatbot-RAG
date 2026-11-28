# Riwayat eval

Satu baris per run, supaya perubahan skor bisa dikaitkan ke langkah yang menyebabkannya. Run dev boleh berulang; run hold-out hanya sekali, di akhir.

## Keputusan per langkah

- **baseline-1, baseline-2:** 93% dan 96%. Selisih satu pertanyaan antar run (A07 berpindah) adalah noise.
- **R1, kriteria grader saja:** 93%, tidak ada perbaikan. A02 dan I03 (perbandingan jam dan angka) tetap ditolak.
- **R1, kriteria plus tiga contoh umum di prompt:** 100% di dua run, jebakan tetap 12/12. **Diambil.**
- **Penggantian kata Avoid di prompt:** 100% di dua run. **Diambil.**
- **R2, kondensasi pertanyaan di setiap giliran:** MRR 0,938 menjadi 0,958 dan 0,946 (selisih antar run hampir sebesar keuntungannya), recall tetap 100%, jawaban tidak berubah, A01 naik dari peringkat 4 ke 2 tetapi D01 turun ke 2. Harganya satu panggilan LLM tambahan per giliran dan TTFT median 3,7 menjadi 4,6 sampai 5,0 detik. **Ditolak.** Kondensasi tetap hanya untuk pertanyaan lanjutan. Tinjau lagi bila Knowledge membesar sampai recall@k turun.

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
