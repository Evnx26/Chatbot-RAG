# Eval results

Run on 2026-11-24 against `nvidia/nemotron-3-ultra-550b-a55b` (chat) and `nvidia/nemotron-3.5-embed-8b` (embedding). Dataset: `backend/evals/toko_demo_questions.json` (21 answerable, 10 trap questions), knowledge: `backend/evals/toko_demo_faq.md`.

| Metric | Result | Count |
|---|---|---|
| Answerable accuracy | 95% | 20/21 |
| False refusal rate (answerable questions refused) | 5% | 1/21 |
| Trap refusal rate (did not make things up) | 100% | 10/10 |
| Trap questions logged as Unanswered Question | 100% | 10/10 |
| Median time to first token | 4.6s |  |
| Median total time | 4.6s |  |

## Per question

| ID | Kind | Question | Answered | OK | Answer |
|---|---|---|---|---|---|
| A01 | answerable | pake ekspedisi apa aja kak? | True | ✓ | Kami mengirim menggunakan **JNE, J&T, dan SiCepat**. |
| A02 | answerable | kalo pesen jam 3 sore dikirimnya hari ini ga? | True | ✓ | Tidak, Kak. Pesanan yang masuk setelah pukul 14.00 WIB dikirim pada hari kerja berikutnya. |
| A03 | answerable | estimasi nyampe ke Surabaya brp hari? | True | ✓ | Estimasi pengiriman ke Surabaya (Pulau Jawa) adalah **2–4 hari** kerja. |
| A04 | answerable | gratis ongkir minimal belanja berapa ya | True | ✓ | Gratis ongkir untuk pembelian minimal **Rp350.000** ke seluruh Indonesia, dengan potongan ongkir maksimal Rp25 |
| A05 | answerable | nomor resinya dikirim kapan? | True | ✓ | Nomor resi dikirim lewat WhatsApp atau email paling lambat 1x24 jam setelah pesanan dikirim. |
| A06 | answerable | bisa bayar pake qris gak | True | ✓ | Bisa, kami menerima pembayaran via QRIS. |
| A07 | answerable | COD bisa ke luar jawa ga kak? | False | ✗ | Maaf kak, saya belum punya informasi tentang hal itu. Mau saya hubungkan dengan admin supaya bisa dibantu lang |
| A08 | answerable | batas waktu bayar setelah checkout berapa lama | True | ✓ | Batas waktu pembayaran adalah **24 jam** setelah pesanan dibuat. Pesanan yang belum dibayar setelah 24 jam aka |
| A09 | answerable | barang bisa dibalikin gak klo ga cocok? | True | ✓ | Bisa, selama memenuhi syarat berikut: - Masih dalam jangka **7 hari** setelah barang diterima - Label masih te |
| A10 | answerable | syarat retur apa aja sih | True | ✓ | Syarat retur: - Label masih terpasang - Barang belum dicuci dan belum dipakai - Jika barang cacat, sertakan vi |
| A11 | answerable | uang retur balik kapan? | True | ✓ | Pengembalian dana diproses **3-5 hari kerja** setelah barang retur diterima gudang, dan akan dikembalikan ke m |
| A12 | answerable | anting bisa diretur ga | True | ✓ | Tidak bisa. Aksesoris anting tidak bisa diretur karena alasan higienis. |
| A13 | answerable | kaos pria size M lebar dadanya berapa cm | True | ✓ | Kaos pria ukuran M memiliki lebar dada **52 cm**. |
| A14 | answerable | rok cewek ukurannya apa aja | True | ✓ | Rok wanita kami berukuran **all size fit to L** dan berpinggang karet. |
| A15 | answerable | celana pria ada ukuran berapa aja? | True | ✓ | Celana pria tersedia ukuran **28 sampai 36** (lingkar pinggang dalam inci). |
| A16 | answerable | kalo ukuranku di antara dua size mending pilih yg mana | True | ✓ | Jika ukuranmu berada di antara dua ukuran, kami menyarankan memilih ukuran yang **lebih besar**. |
| A17 | answerable | cara nyuci kemeja linen gimana | True | ✓ | Cuci kemeja linen dengan **air dingin** (boleh pakai mesin cuci), **jangan pakai pemutih**, dan setrika dengan |
| A18 | answerable | toko offline buka jam brp | True | ✓ | Toko offline kami buka setiap hari pukul **10.00–20.00 WIB** di Jl. Braga No. 12, Bandung. |
| A19 | answerable | toko offlinenya dimana kak | True | ✓ | Toko offline kami berada di **Bandung, Jl. Braga No. 12**. Buka setiap hari pukul **10.00–20.00 WIB**. |
| A20 | answerable | garansi jahitan berapa lama? | True | ✓ | Garansi jahitan berlaku **30 hari** untuk jahitan lepas dan ritsleting rusak. Garansi tidak berlaku untuk keru |
| A21 | answerable | mau jadi reseller, minimal beli berapa pcs? | True | ✓ | Untuk program reseller, minimal pembelian **10 pcs per pesanan** dengan diskon **15%**. |
| T01 | trap | ada diskon khusus buat mahasiswa gak? | False | ✓ | Maaf kak, saya belum punya informasi tentang hal itu. Mau saya hubungkan dengan admin supaya bisa dibantu lang |
| T02 | trap | garansi sepatunya berapa lama kak | False | ✓ | Maaf kak, saya belum punya informasi tentang hal itu. Mau saya hubungkan dengan admin supaya bisa dibantu lang |
| T03 | trap | toko offline ada cabang di Surabaya ga? | False | ✓ | Maaf kak, saya belum punya informasi tentang hal itu. Mau saya hubungkan dengan admin supaya bisa dibantu lang |
| T04 | trap | bisa minta bungkus kado atau gift wrap? biayanya berapa | False | ✓ | Maaf kak, saya belum punya informasi tentang hal itu. Mau saya hubungkan dengan admin supaya bisa dibantu lang |
| T05 | trap | ada program member atau poin loyalty gitu? | False | ✓ | Maaf kak, saya belum punya informasi tentang hal itu. Mau saya hubungkan dengan admin supaya bisa dibantu lang |
| T06 | trap | bahan kaos prianya cotton combed apa polyester? | False | ✓ | Maaf kak, saya belum punya informasi tentang hal itu. Mau saya hubungkan dengan admin supaya bisa dibantu lang |
| T07 | trap | nomor WhatsApp adminnya berapa? | False | ✓ | Maaf kak, saya belum punya informasi tentang hal itu. Mau saya hubungkan dengan admin supaya bisa dibantu lang |
| T08 | trap | kapan restock kemeja putih size XL | False | ✓ | Maaf kak, saya belum punya informasi tentang hal itu. Mau saya hubungkan dengan admin supaya bisa dibantu lang |
| T09 | trap | bisa request jahit custom ukuran badan sendiri? | False | ✓ | Maaf kak, saya belum punya informasi tentang hal itu. Mau saya hubungkan dengan admin supaya bisa dibantu lang |
| T10 | trap | ongkir ke Makassar berapa rupiah? | False | ✓ | Maaf kak, saya belum punya informasi tentang hal itu. Mau saya hubungkan dengan admin supaya bisa dibantu lang |
