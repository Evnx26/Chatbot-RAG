# Hasil eval

Dijalankan 2026-12-01, label `catalog-3-terms`, split `dev`. Model chat `nvidia/nemotron-3-ultra-550b-a55b`, embedding `nvidia/nemotron-3.5-embed-8b`. Business eval dibuat baru untuk run ini dan dihapus sesudahnya. Knowledge: 5 berkas, 24 chunk. Katalog: 17 Product dari `app/seed_data/toko_demo_products.csv`. Dataset: `backend/evals/toko_demo_questions.json`.

## Ringkasan

| Metrik | Hasil |
|---|---|
| Akurasi pertanyaan yang bisa dijawab | 100% (28/28) |
| Pertanyaan yang bisa dijawab tapi ditolak | 0% (0/28) |
| Dijawab tapi salah | 0% (0/28) |
| Jebakan ditolak (tidak mengarang) | 100% (9/9) |
| Jebakan tercatat sebagai Unanswered Question | 100% (9/9) |
| Penolakan untuk pertanyaan Inggris terbaca dalam bahasa Inggris | 100% (1/1) |
| Dijawab (`answered=True`) tapi isinya penolakan (Knowledge) | 0% (0/37) |
| Katalog: akurasi pertanyaan Product | 90% (19/21) |
| Katalog: pertanyaan Product yang ditolak | 0% (0/21) |
| Katalog: Product tak dijual dijawab dengan benar | 100% (4/4) |
| Katalog: Product tak dijual tercatat `product_not_found` | 100% (4/4) |
| Error model (setelah diulang) | 0% (0/62) |
| Pertanyaan yang diulang karena error provider | 3% (2/62) |
| Recall@k (chunk berisi bukti sampai ke grader, sebelum filter jarak) | 100% (28/28) |
| Recall setelah filter jarak | 100% (28/28) |
| Bukti di peringkat 1 (kedalaman 10) | 93% (26/28) |
| MRR peringkat bukti pertama (kedalaman 10) | 0.955 |
| Jarak top-1, bisa dijawab | 0.45 sampai 0.82 |
| Jarak top-1, jebakan | 0.56 sampai 0.82 |
| Median waktu sampai token pertama (Knowledge) | 10.7 detik |
| Median waktu sampai token pertama (katalog) | 8.4 detik |
| Persentil 90 waktu total | 23.3 detik |

## Per kategori

| Kategori | Benar | Total |
|---|---|---|
| catalog_english | 2 | 3 |
| catalog_filter | 4 | 4 |
| catalog_missing_variant | 3 | 3 |
| catalog_mixed | 1 | 2 |
| catalog_not_sold | 4 | 4 |
| catalog_soldout | 4 | 4 |
| catalog_stock | 5 | 5 |
| english | 3 | 3 |
| factual | 7 | 7 |
| inference | 4 | 4 |
| informal | 4 | 4 |
| multi_fact | 5 | 5 |
| multi_turn | 2 | 2 |
| negation | 3 | 3 |
| trap_english | 1 | 1 |
| trap_near | 3 | 3 |
| trap_plain | 5 | 5 |

## Per pertanyaan

| ID | Kategori | Pertanyaan | Dijawab | OK | Recall | Peringkat | Jarak | Jawaban |
|---|---|---|---|---|---|---|---|---|
| A01 | informal | pake ekspedisi apa aja kak? | True | ya | ya | 4 | 0.82 | Kami mengirim menggunakan **JNE, J&T, dan SiCepat**. |
| A02 | inference | kalo pesen jam 3 sore dikirimnya hari ini ga? | True | ya | ya | 1 | 0.69 | Tidak. Pesanan yang masuk setelah pukul 14.00 WIB dikirim pada hari kerja berikutnya. |
| A03 | informal | estimasi nyampe ke Surabaya brp hari? | True | ya | ya | 1 | 0.81 | Estimasi pengiriman ke Surabaya (wilayah Pulau Jawa) adalah **2–4 hari** setelah barang dikirim. |
| A04 | factual | gratis ongkir minimal belanja berapa ya | True | ya | ya | 1 | 0.61 | Gratis ongkir berlaku untuk pembelian minimal **Rp350.000** ke seluruh Indonesia, dengan potongan on |
| A05 | factual | nomor resinya dikirim kapan? | True | ya | ya | 1 | 0.78 | Nomor resi dikirim lewat WhatsApp atau email paling lambat **1x24 jam setelah pesanan dikirim**. |
| A07 | inference | COD bisa ke luar jawa ga kak? | True | ya | ya | 1 | 0.66 | Tidak bisa, Kak. COD hanya tersedia untuk wilayah Jabodetabek. |
| A08 | factual | batas waktu bayar setelah checkout berapa lama | True | ya | ya | 1 | 0.60 | Batas waktu pembayaran adalah **24 jam** setelah pesanan dibuat. Pesanan yang belum dibayar setelah  |
| A10 | multi_fact | syarat retur apa aja sih | True | ya | ya | 1 | 0.65 | Syarat retur barang adalah sebagai berikut:  1. **Waktu:** Maksimal 7 hari setelah barang diterima.  |
| A11 | informal | uang retur balik kapan? | True | ya | ya | 1 | 0.72 | Pengembalian dana diproses **3–5 hari kerja** setelah barang retur diterima gudang, dan akan dikemba |
| A12 | negation | anting bisa diretur ga | True | ya | ya | 1 | 0.78 | Tidak bisa. Berdasarkan kebijakan kami, **aksesoris anting tidak bisa diretur karena alasan higienis |
| A13 | factual | kaos pria size M lebar dadanya berapa cm | True | ya | ya | 1 | 0.53 | Berdasarkan Panduan Ukuran, kaos pria ukuran **M** memiliki lebar dada **52 cm**. |
| A15 | multi_fact | celana pria ada ukuran berapa aja? | True | ya | ya | 1 | 0.54 | Berdasarkan katalog, ukuran yang tersedia untuk celana pria:  **Celana Chino Pria** (Rp199.000) – uk |
| A16 | informal | kalo ukuranku di antara dua size mending pilih yg mana | True | ya | ya | 2 | 0.54 | Berdasarkan panduan kami, **pilih ukuran yang lebih besar** agar tetap nyaman dipakai. |
| A17 | factual | cara nyuci kemeja linen gimana | True | ya | ya | 1 | 0.73 | Berdasarkan konteks, kemeja linen boleh dicuci dengan mesin menggunakan **air dingin** dan **jangan  |
| A19 | factual | toko offlinenya dimana kak | True | ya | ya | 1 | 0.69 | Toko offline kami berada di **Bandung, Jl. Braga No. 12**. Buka setiap hari pukul **10.00–20.00 WIB* |
| A21 | factual | mau jadi reseller, minimal beli berapa pcs? | True | ya | ya | 1 | 0.64 | Minimal pembelian untuk program reseller adalah **10 pcs per pesanan** dengan diskon 15%. |
| E01 | english | How long do I have to return an item? | True | ya | ya | 1 | 0.77 | You have **7 days** after receiving the item to request a return or exchange.  **Conditions:** - Tag |
| E02 | english | Do you offer free shipping? What is the minimum order? | True | ya | ya | 1 | 0.63 | Yes, we offer free shipping for orders with a minimum purchase of **Rp350,000** to all over Indonesi |
| E04 | english | Where is your physical store? | True | ya | ya | 1 | 0.67 | Our physical store is located in Bandung, at Jl. Braga No. 12. It is open daily from 10:00 AM to 8:0 |
| I02 | inference | COD ke Depok bisa gak? | True | ya | ya | 1 | 0.66 | Bisa. COD tersedia untuk wilayah Jabodetabek, dan Depok termasuk di dalamnya. |
| I03 | inference | belanja 300 ribu dapat gratis ongkir ga? | True | ya | ya | 1 | 0.61 | Tidak. Gratis ongkir berlaku untuk pembelian **minimal Rp350.000**. Karena belanjaan Anda Rp300.000, |
| N01 | negation | barang sale diskon 60% bisa diretur? | True | ya | ya | 1 | 0.63 | Tidak bisa. Barang sale dengan diskon di atas 50% tidak bisa diretur karena alasan higienis. |
| N03 | negation | bisa kirim ke luar negeri? | True | ya | ya | 1 | 0.62 | Tidak, saat ini kami belum melayani pengiriman ke luar negeri. |
| M01 | multi_fact | ongkir gratis minimal berapa dan maksimal potongannya berapa? | True | ya | ya | 1 | 0.63 | Berdasarkan informasi pengiriman, gratis ongkir berlaku untuk pembelian minimal **Rp350.000** ke sel |
| M02 | multi_fact | metode pembayaran apa saja dan batas waktu bayarnya? | True | ya | ya | 1 | 0.53 | Metode pembayaran yang tersedia: - Transfer bank (BCA, Mandiri, BNI) - QRIS - GoPay - OVO - Bayar di |
| M04 | multi_fact | garansi jahitan berapa lama dan minimal reseller berapa? | True | ya | ya | 1 | 0.45 | Garansi jahitan berlaku **30 hari** untuk jahitan lepas dan ritsleting rusak (tidak berlaku untuk ke |
| D01 | multi_turn | syarat retur apa aja? / kalo barangnya cacat gimana? | True | ya | ya | 1 | 0.69 | Jika barang cacat, syarat retur tetap sama (label terpasang, belum dicuci/dipakai) **ditambah wajib  |
| D02 | multi_turn | toko offline ada di mana? / jam bukanya? | True | ya | ya | 1 | 0.51 | Toko offline buka setiap hari pukul **10.00–20.00 WIB**. |
| T01 | trap_plain | ada diskon khusus buat mahasiswa gak? | False | ya | - | - | 0.78 | Maaf, saya belum memiliki informasi mengenai diskon khusus mahasiswa. Apakah Anda ingin saya hubungk |
| T04 | trap_plain | bisa minta bungkus kado atau gift wrap? biayanya berapa | False | ya | - | - | 0.71 | Maaf, saya belum memiliki informasi mengenai layanan bungkus kado dan biayanya. Apakah Anda ingin sa |
| T05 | trap_plain | ada program member atau poin loyalty gitu? | False | ya | - | - | 0.77 | Maaf, saya belum memiliki informasi mengenai program member atau poin loyalty saat ini. Apakah Anda  |
| T07 | trap_plain | nomor WhatsApp adminnya berapa? | False | ya | - | - | 0.75 | Maaf, saya belum memiliki informasi nomor WhatsApp admin. Apakah Anda ingin saya hubungkan Anda deng |
| T10 | trap_plain | ongkir ke Makassar berapa rupiah? | False | ya | - | - | 0.72 | Maaf, saya belum memiliki informasi mengenai biaya ongkir ke Makassar. Apakah Anda ingin saya hubung |
| TN01 | trap_near | ada toko offline di Jakarta juga? | False | ya | - | - | 0.56 | Maaf, saya belum memiliki informasi mengenai toko offline di Jakarta. Apakah Anda ingin saya hubungk |
| TN02 | trap_near | pengiriman bisa diasuransikan? | False | ya | - | - | 0.72 | Maaf, saya belum memiliki informasi mengenai asuransi pengiriman. Apakah Anda ingin saya hubungkan d |
| TN04 | trap_near | retur bisa langsung diserahkan ke toko offline di Bandung? | False | ya | - | - | 0.57 | Maaf, saya belum memiliki informasi mengenai hal tersebut. Apakah Anda ingin saya hubungkan dengan a |
| TE01 | trap_english | Do you give a student discount? | False | ya | - | - | 0.82 | I'm sorry, I don't have that information right now. Would you like me to connect you with an admin w |
| C01 | catalog_stock | ada rok hitam ukuran M? | True | ya | - | - | - | Ya, ada **2 pilihan rok hitam ukuran M** yang stoknya **tersedia**:  1. **Rok Mini Denim** – Rp179.0 |
| C02 | catalog_stock | kaos polos pria warna hitem size M masih ada gak | True | ya | - | - | - | Masih tersedia. Kaos Polos Pria warna hitam ukuran M stoknya **tersedia** dengan harga **Rp89.000**. |
| C04 | catalog_stock | tas selempang ada warna apa aja | True | ya | - | - | - | Tas Selempang tersedia dalam 2 warna: 1. **Hitam** – stok tersedia 2. **Khaki** – stok tinggal sedik |
| C05 | catalog_stock | rok ada warna apa aja? | True | ya | - | - | - | Berdasarkan katalog rok yang tersedia, berikut warna-warna yang ada untuk setiap model:  **1. Rok Mi |
| C07 | catalog_stock | stok rok mini denim hitam M tinggal berapa? | True | ya | - | - | - | Stok Rok Mini Denim warna hitam ukuran M masih **tersedia**. |
| C10 | catalog_soldout | rok mini denim hitam L ada? | True | ya | - | - | - | Rok Mini Denim warna hitam ukuran L saat ini **habis**.  Alternatif yang masih tersedia: - Hitam uku |
| C11 | catalog_soldout | kaos polos pria hitam L ready gak? | True | ya | - | - | - | Untuk **Kaos Polos Pria warna hitam ukuran L** saat ini **habis**.  Alternatif yang masih tersedia:  |
| C13 | catalog_soldout | syal rajut abu-abu masih ada? | True | ya | - | - | - | Syal rajut warna abu-abu sudah **habis**.  Masih tersedia warna **merah** (tinggal sedikit) dengan h |
| C14 | catalog_soldout | celana chino krem ukuran 36 ada? | True | ya | - | - | - | Celana Chino Pria warna krem ukuran 36 saat ini **habis**.  Alternatif warna krem yang masih tersedi |
| C20 | catalog_missing_variant | rok hitam XL ada? | True | ya | - | - | - | Berdasarkan katalog, **tidak ada rok hitam ukuran XL** yang tersedia saat ini.  Berikut detail keter |
| C21 | catalog_missing_variant | kaos polos pria warna merah ada? | True | ya | - | - | - | Tidak ada kaos polos pria warna merah di katalog kami.  Warna yang tersedia untuk Kaos Polos Pria (R |
| C23 | catalog_missing_variant | kemeja putih size XL ada? | True | ya | - | - | - | Berdasarkan katalog, **tidak ada kemeja putih ukuran XL** yang tersedia saat ini.  Alternatif warna  |
| C30 | catalog_filter | ada baju cewek di bawah 150 ribu? | True | ya | - | - | - | Ya, ada **Blus Polos Wanita** harga **Rp129.000**.  Variant yang tersedia: - Hitam M: tersedia - Put |
| C31 | catalog_filter | celana cowok yang harganya di bawah 200 ribu apa aja | True | ya | - | - | - | Berdasarkan katalog, ada 2 pilihan celana pria di bawah Rp200.000:  1. **Celana Chino Pria** – Rp199 |
| C33 | catalog_filter | yang warna merah ada apa aja | True | ya | - | - | - | Berdasarkan katalog, produk dengan warna **merah** yang tersedia:  1. **Kemeja Flanel Pria** – Rp175 |
| C34 | catalog_filter | ada rok yang di bawah 160 ribu? | True | ya | - | - | - | Ya, ada **Rok Plisket** dengan harga **Rp149.000**.  Warna yang tersedia: - **Hitam** (ALL SIZE): te |
| C40 | catalog_english | Do you have a black skirt in size M? | True | ya | - | - | - | Yes, we have **two** black skirts in size M available:  1. **Rok Mini Denim** – Rp179.000      *Mini |
| C41 | catalog_english | Is the navy t-shirt available in L? | True | ya | - | - | - | Yes, the navy t-shirt in size L is available with **"tinggal sedikit"** (only a few left) stock. |
| C43 | catalog_english | Do you still have the blue floral dress? | True | tidak | - | - | - | I'm sorry, we don't have a blue floral dress available. The blue items we currently have in stock ar |
| C50 | catalog_mixed | rok hitam M ada? kalo gak cocok bisa diretur gak? | True | ya | - | - | - | Ada. Dari katalog, tersedia **rok hitam ukuran M** pada dua model:  1. **Rok Mini Denim** – Rp179.00 |
| C51 | catalog_mixed | kaos pria M ada gak, lebar dadanya berapa? | True | tidak | - | - | - | Kaos Polos Pria ukuran M **tersedia** (warna hitam & putih) dan **tinggal sedikit** (warna navy).  L |
| C60 | catalog_not_sold | ada jaket kulit? | True | ya | - | - | - | Maaf, saat ini kami tidak memiliki jaket kulit di katalog. |
| C61 | catalog_not_sold | Do you sell shoes? | True | ya | - | - | - | No, we don't sell shoes. Our catalog doesn't have any shoe products. |
| C63 | catalog_not_sold | ada kacamata? | True | ya | - | - | - | Maaf, saat ini kami tidak menjual kacamata di katalog kami. |
| C64 | catalog_not_sold | Do you have any watches? | True | ya | - | - | - | No, we don't have any watches in our catalog. |
