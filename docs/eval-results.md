# Hasil eval

Dijalankan 2026-11-29, label `holdout-final`, split `holdout`. Model chat `nvidia/nemotron-3-ultra-550b-a55b`, embedding `nvidia/nemotron-3.5-embed-8b`. Business eval dibuat baru untuk run ini dan dihapus sesudahnya. Knowledge: 5 berkas, 23 chunk. Dataset: `backend/evals/toko_demo_questions.json`.

## Ringkasan

| Metrik | Hasil |
|---|---|
| Akurasi pertanyaan yang bisa dijawab | 100% (11/11) |
| Pertanyaan yang bisa dijawab tapi ditolak | 0% (0/11) |
| Dijawab tapi salah | 0% (0/11) |
| Jebakan ditolak (tidak mengarang) | 100% (6/6) |
| Jebakan tercatat sebagai Unanswered Question | 100% (6/6) |
| Penolakan untuk pertanyaan Inggris ditulis dalam bahasa Inggris | 0% (0/1) |
| Dijawab (`answered=True`) tapi isinya penolakan | 0% (0/17) |
| Error model (setelah diulang) | 0% (0/17) |
| Pertanyaan yang diulang karena error provider | 18% (3/17) |
| Recall@k (chunk berisi bukti sampai ke grader, sebelum filter jarak) | 100% (11/11) |
| Recall setelah filter jarak | 100% (11/11) |
| Bukti di peringkat 1 (kedalaman 10) | 91% (10/11) |
| MRR peringkat bukti pertama (kedalaman 10) | 0.955 |
| Jarak top-1, bisa dijawab | 0.49 sampai 0.65 |
| Jarak top-1, jebakan | 0.56 sampai 0.80 |
| Median waktu sampai token pertama | 7.1 detik |
| Persentil 90 waktu total | 29.6 detik |

## Per kategori

| Kategori | Benar | Total |
|---|---|---|
| english | 1 | 1 |
| factual | 3 | 3 |
| inference | 2 | 2 |
| informal | 1 | 1 |
| multi_fact | 2 | 2 |
| multi_turn | 1 | 1 |
| negation | 1 | 1 |
| trap_english | 1 | 1 |
| trap_near | 2 | 2 |
| trap_plain | 3 | 3 |

## Per pertanyaan

| ID | Kategori | Pertanyaan | Dijawab | OK | Recall | Peringkat | Jarak | Jawaban |
|---|---|---|---|---|---|---|---|---|
| A06 | factual | bisa bayar pake qris gak | True | ya | ya | 1 | 0.65 | Bisa. Metode pembayaran yang tersedia meliputi QRIS, transfer bank (BCA, Mandiri, BNI), GoPay, dan O |
| A09 | informal | barang bisa dibalikin gak klo ga cocok? | True | ya | ya | 2 | 0.65 | Bisa, selama memenuhi syarat berikut:  **Waktu:** Maksimal 7 hari setelah barang diterima.   **Kondi |
| A14 | factual | rok cewek ukurannya apa aja | True | ya | ya | 1 | 0.58 | Rok wanita kami berukuran **all size fit to L** dan menggunakan **pinggang karet** sehingga nyaman m |
| A18 | multi_fact | toko offline buka jam brp | True | ya | ya | 1 | 0.63 | Toko offline kami buka setiap hari pukul **10.00–20.00 WIB** di Jl. Braga No. 12, Bandung. |
| A20 | factual | garansi jahitan berapa lama? | True | ya | ya | 1 | 0.61 | Garansi jahitan berlaku **30 hari** untuk jahitan lepas dan ritsleting rusak. Garansi tidak berlaku  |
| E03 | english | Which payment methods do you accept? | True | ya | ya | 1 | 0.60 | We accept the following payment methods: - Bank transfer (BCA, Mandiri, BNI) - QRIS - GoPay - OVO -  |
| I01 | inference | kalo aku order jam 10 pagi, dikirim kapan? | True | ya | ya | 1 | 0.57 | Pesanan yang masuk sebelum pukul 14.00 WIB dikirim di hari yang sama. Jadi jika Anda order jam 10.00 |
| I04 | inference | udah 10 hari sejak barang sampai, masih bisa retur? | True | ya | ya | 1 | 0.64 | Tidak bisa. Retur atau penukaran hanya dapat dilakukan dalam **7 hari** setelah barang diterima. Kar |
| N02 | negation | bisa bayar pakai kartu kredit? | True | ya | ya | 1 | 0.61 | Tidak bisa. Saat ini kami belum menerima pembayaran dengan kartu kredit. Metode yang tersedia: trans |
| M03 | multi_fact | kaos pria M dan L lebar dadanya berapa? | True | ya | ya | 1 | 0.54 | Berdasarkan panduan ukuran:  *   **Ukuran M:** Lebar dada **52 cm** *   **Ukuran L:** Lebar dada **5 |
| D03 | multi_turn | kaos pria size M lebar dadanya berapa? / kalo L? | True | ya | ya | 1 | 0.49 | Berdasarkan Panduan Ukuran, kaos pria ukuran **L memiliki lebar dada 55 cm**. |
| T03 | trap_plain | toko offline ada cabang di Surabaya ga? | False | ya | - | - | 0.74 | Maaf, saya belum memiliki informasi mengenai lokasi toko offline kami. Apakah Anda ingin saya hubung |
| T06 | trap_plain | bahan kaos prianya cotton combed apa polyester? | False | ya | - | - | 0.70 | Maaf, saya belum memiliki informasi mengenai bahan kaos pria tersebut. Apakah Anda ingin saya hubung |
| T09 | trap_plain | bisa request jahit custom ukuran badan sendiri? | False | ya | - | - | 0.56 | Maaf kak, saya belum punya informasi tentang hal itu. Mau saya hubungkan dengan admin supaya bisa di |
| TN03 | trap_near | ada pengiriman instan atau sameday lewat Gojek? | False | ya | - | - | 0.65 | Maaf, saya belum memiliki informasi mengenai layanan pengiriman instan atau same day via Gojek. Apak |
| TN06 | trap_near | admin tetap balas chat pas libur nasional? | False | ya | - | - | 0.75 | Maaf, saya belum memiliki informasi mengenai jadwal balas chat admin saat libur nasional. Mau saya h |
| TE03 | trap_english | Do you offer gift cards? | False | ya | - | - | 0.80 | Maaf kak, saya belum punya informasi tentang hal itu. Mau saya hubungkan dengan admin supaya bisa di |
