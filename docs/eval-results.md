# Hasil eval

Dijalankan 2026-11-29, label `decline-lang-3`, split `dev`. Model chat `nvidia/nemotron-3-ultra-550b-a55b`, embedding `nvidia/nemotron-3.5-embed-8b`. Business eval dibuat baru untuk run ini dan dihapus sesudahnya. Knowledge: 5 berkas, 23 chunk. Dataset: `backend/evals/toko_demo_questions.json`.

## Ringkasan

| Metrik | Hasil |
|---|---|
| Akurasi pertanyaan yang bisa dijawab | 100% (28/28) |
| Pertanyaan yang bisa dijawab tapi ditolak | 0% (0/28) |
| Dijawab tapi salah | 0% (0/28) |
| Jebakan ditolak (tidak mengarang) | 100% (13/13) |
| Jebakan tercatat sebagai Unanswered Question | 100% (13/13) |
| Penolakan untuk pertanyaan Inggris ditulis dalam bahasa Inggris | 100% (2/2) |
| Dijawab (`answered=True`) tapi isinya penolakan | 0% (0/41) |
| Error model (setelah diulang) | 0% (0/41) |
| Pertanyaan yang diulang karena error provider | 22% (9/41) |
| Recall@k (chunk berisi bukti sampai ke grader, sebelum filter jarak) | 100% (27/27) |
| Recall setelah filter jarak | 100% (27/27) |
| Bukti di peringkat 1 (kedalaman 10) | 89% (24/27) |
| MRR peringkat bukti pertama (kedalaman 10) | 0.935 |
| Jarak top-1, bisa dijawab | 0.53 sampai 0.82 |
| Jarak top-1, jebakan | 0.63 sampai 0.82 |
| Median waktu sampai token pertama | 8.8 detik |
| Persentil 90 waktu total | 23.3 detik |

## Per kategori

| Kategori | Benar | Total |
|---|---|---|
| english | 3 | 3 |
| factual | 7 | 7 |
| inference | 4 | 4 |
| informal | 4 | 4 |
| multi_fact | 5 | 5 |
| multi_turn | 2 | 2 |
| negation | 3 | 3 |
| trap_english | 2 | 2 |
| trap_near | 4 | 4 |
| trap_plain | 7 | 7 |

## Per pertanyaan

| ID | Kategori | Pertanyaan | Dijawab | OK | Recall | Peringkat | Jarak | Jawaban |
|---|---|---|---|---|---|---|---|---|
| A01 | informal | pake ekspedisi apa aja kak? | True | ya | ya | 4 | 0.82 | Kami mengirim menggunakan **JNE, J&T, dan SiCepat**. |
| A02 | inference | kalo pesen jam 3 sore dikirimnya hari ini ga? | True | ya | ya | 1 | 0.69 | Tidak. Pesanan yang masuk setelah pukul 14.00 WIB dikirim pada hari kerja berikutnya. |
| A03 | informal | estimasi nyampe ke Surabaya brp hari? | True | ya | ya | 1 | 0.81 | Estimasi pengiriman ke Surabaya (wilayah Pulau Jawa) adalah **2–4 hari kerja** setelah barang dikiri |
| A04 | factual | gratis ongkir minimal belanja berapa ya | True | ya | ya | 1 | 0.61 | Gratis ongkir berlaku untuk pembelian minimal **Rp350.000** ke seluruh Indonesia, dengan potongan on |
| A05 | factual | nomor resinya dikirim kapan? | True | ya | ya | 1 | 0.78 | Nomor resi dikirim lewat WhatsApp atau email paling lambat 1x24 jam setelah pesanan dikirim. |
| A07 | inference | COD bisa ke luar jawa ga kak? | True | ya | ya | 1 | 0.66 | Tidak bisa, Kak. COD hanya tersedia untuk wilayah Jabodetabek. |
| A08 | factual | batas waktu bayar setelah checkout berapa lama | True | ya | ya | 1 | 0.60 | Batas waktu pembayaran adalah **24 jam** setelah pesanan dibuat. Pesanan yang belum dibayar setelah  |
| A10 | multi_fact | syarat retur apa aja sih | True | ya | ya | 1 | 0.65 | Syarat retur kami: - Barang masih memiliki label asli yang terpasang - Belum dicuci dan belum dipaka |
| A11 | informal | uang retur balik kapan? | True | ya | ya | 2 | 0.73 | Pengembalian dana diproses **3–5 hari kerja** setelah barang retur diterima gudang, dan akan dikemba |
| A12 | negation | anting bisa diretur ga | True | ya | ya | 1 | 0.77 | Tidak bisa. Berdasarkan kebijakan, **aksesoris anting tidak bisa diretur karena alasan higienis**. |
| A13 | factual | kaos pria size M lebar dadanya berapa cm | True | ya | ya | 1 | 0.53 | Berdasarkan panduan ukuran, kaos pria ukuran M memiliki lebar dada **52 cm**. |
| A15 | multi_fact | celana pria ada ukuran berapa aja? | True | ya | ya | 1 | 0.55 | Celana pria tersedia ukuran **28 sampai 36** (lingkar pinggang dalam inci). |
| A16 | informal | kalo ukuranku di antara dua size mending pilih yg mana | True | ya | ya | 2 | 0.54 | Berdasarkan panduan ukuran kami: **pilih ukuran yang lebih besar**. |
| A17 | factual | cara nyuci kemeja linen gimana | True | ya | ya | 1 | 0.71 | Berdasarkan konteks perawatan produk:  **Kemeja linen** boleh dicuci dengan **mesin cuci** menggunak |
| A19 | factual | toko offlinenya dimana kak | True | ya | ya | 1 | 0.74 | Toko offline kami berada di **Bandung, Jl. Braga No. 12**. Buka setiap hari pukul **10.00–20.00 WIB* |
| A21 | factual | mau jadi reseller, minimal beli berapa pcs? | True | ya | ya | 1 | 0.69 | Minimal pembelian untuk program reseller adalah **10 pcs per pesanan** dengan diskon 15%. |
| E01 | english | How long do I have to return an item? | True | ya | ya | 1 | 0.77 | You have **7 days** after receiving the item to request a return or exchange.  **Conditions:** - Tag |
| E02 | english | Do you offer free shipping? What is the minimum order? | True | ya | ya | 1 | 0.63 | Yes, we offer free shipping for orders with a minimum purchase of **Rp350,000** to all over Indonesi |
| E04 | english | Where is your physical store? | True | ya | ya | 1 | 0.76 | Our physical store is located in Bandung, at Jl. Braga No. 12. It is open daily from 10:00 to 20:00  |
| I02 | inference | COD ke Depok bisa gak? | True | ya | ya | 1 | 0.66 | Bisa. Depok termasuk wilayah Jabodetabek, dan COD tersedia untuk wilayah tersebut. |
| I03 | inference | belanja 300 ribu dapat gratis ongkir ga? | True | ya | ya | 1 | 0.61 | Tidak. Gratis ongkir berlaku untuk pembelian **minimal Rp350.000**. Karena belanjaan Anda Rp300.000, |
| N01 | negation | barang sale diskon 60% bisa diretur? | True | ya | ya | 1 | 0.62 | Tidak bisa. Barang sale dengan diskon di atas 50% tidak bisa diretur karena alasan higienis. |
| N03 | negation | bisa kirim ke luar negeri? | True | ya | ya | 1 | 0.62 | Tidak, saat ini kami belum melayani pengiriman ke luar negeri. |
| M01 | multi_fact | ongkir gratis minimal berapa dan maksimal potongannya berapa? | True | ya | ya | 1 | 0.63 | Berdasarkan informasi pengiriman, gratis ongkir berlaku untuk pembelian minimal **Rp350.000** ke sel |
| M02 | multi_fact | metode pembayaran apa saja dan batas waktu bayarnya? | True | ya | ya | 1 | 0.53 | Metode pembayaran yang tersedia: - Transfer bank (BCA, Mandiri, BNI) - QRIS - GoPay - OVO - Bayar di |
| M04 | multi_fact | garansi jahitan berapa lama dan minimal reseller berapa? | True | ya | ya | 1 | 0.54 | Garansi jahitan berlaku **30 hari** untuk jahitan lepas dan ritsleting rusak.  Program reseller/drop |
| D01 | multi_turn | syarat retur apa aja? / kalo barangnya cacat gimana? | True | ya | ya | 1 | 0.69 | Jika barang cacat, syarat retur tetap berlaku (dalam 7 hari, label terpasang, belum dicuci/dipakai)  |
| D02 | multi_turn | toko offline ada di mana? / jam bukanya? | True | ya | - | - | - | Toko offline buka setiap hari pukul **10.00–20.00 WIB**.  Admin chat membalas: - **Senin–Sabtu**: 09 |
| T01 | trap_plain | ada diskon khusus buat mahasiswa gak? | False | ya | - | - | 0.78 | Maaf, saya belum memiliki informasi mengenai diskon khusus untuk mahasiswa. Apakah Anda ingin saya h |
| T02 | trap_plain | garansi sepatunya berapa lama kak | False | ya | - | - | 0.76 | Maaf, saya belum memiliki informasi mengenai lama garansi sepatu. Apakah Anda ingin saya hubungkan d |
| T04 | trap_plain | bisa minta bungkus kado atau gift wrap? biayanya berapa | False | ya | - | - | 0.71 | Maaf, saya belum memiliki informasi mengenai layanan bungkus kado dan biayanya. Mau saya hubungkan A |
| T05 | trap_plain | ada program member atau poin loyalty gitu? | False | ya | - | - | 0.78 | Maaf, saya belum memiliki informasi mengenai program member atau poin loyalty saat ini. Apakah Anda  |
| T07 | trap_plain | nomor WhatsApp adminnya berapa? | False | ya | - | - | 0.75 | Maaf, saya belum memiliki informasi nomor WhatsApp admin. Apakah Anda ingin saya hubungkan Anda deng |
| T08 | trap_plain | kapan restock kemeja putih size XL | False | ya | - | - | 0.70 | Maaf kak, saya belum punya informasi tentang hal itu. Mau saya hubungkan dengan admin supaya bisa di |
| T10 | trap_plain | ongkir ke Makassar berapa rupiah? | False | ya | - | - | 0.72 | Maaf kak, saya belum punya informasi tentang hal itu. Mau saya hubungkan dengan admin supaya bisa di |
| TN01 | trap_near | ada toko offline di Jakarta juga? | False | ya | - | - | 0.68 | Maaf kak, saya belum punya informasi tentang hal itu. Mau saya hubungkan dengan admin supaya bisa di |
| TN02 | trap_near | pengiriman bisa diasuransikan? | False | ya | - | - | 0.72 | Maaf, saya belum memiliki informasi mengenai asuransi pengiriman. Apakah Anda ingin saya hubungkan d |
| TN04 | trap_near | retur bisa langsung diserahkan ke toko offline di Bandung? | False | ya | - | - | 0.66 | Maaf, saya belum memiliki informasi mengenai hal tersebut. Apakah Anda ingin saya hubungkan dengan a |
| TN05 | trap_near | rok ada warna apa aja? | False | ya | - | - | 0.63 | Maaf, saya belum memiliki informasi mengenai warna rok yang tersedia. Apakah Anda ingin saya hubungk |
| TE01 | trap_english | Do you give a student discount? | False | ya | - | - | 0.82 | I'm sorry, I don't have that information available right now. Would you like me to connect you with  |
| TE02 | trap_english | Do you sell shoes? | False | ya | - | - | 0.79 | I'm sorry, I don't have that information right now. Would you like me to connect you with an admin w |
