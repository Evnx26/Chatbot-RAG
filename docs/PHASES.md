# Fase Pengerjaan

Setiap fase adalah vertical slice: BE, AI, dan FE untuk satu fitur, sehingga di akhir fase selalu ada sesuatu yang bisa didemokan. Fase selesai hanya kalau semua poin **Selesai kalau** terpenuhi dan test-nya hijau. Project ini hanya berjalan lokal lewat `docker-compose`, tanpa deploy.

Status: ⬜ belum · 🟨 sedang · ✅ selesai

## Target project (diputuskan 2026-12-02)

Project ini adalah **portofolio untuk Upwork**, dan tujuannya bisa segera dipakai untuk melamar job kecil seperti chatbot website, chatbot dari dokumen, atau customer support bot. Garis finish-nya: **Fase 2 dikunci, Fase 3 versi ramping, lalu Fase 3B (bahan portofolio)**. Fase 4–6 menjadi opsional, dan dikerjakan hanya kalau user memintanya setelah portofolio siap. Fitur yang menarik tapi tidak dibutuhkan untuk mencapai garis finish masuk ke [Backlog](#backlog) di bagian bawah.

Fashion adalah **dataset demo**, bukan batas produk. Produknya dibingkai sebagai "AI customer support & sales chatbot untuk toko online kecil".

## ✅ Fase 0 – Fondasi

- Monorepo `backend/`, `frontend/`, `widget/` dan `docker-compose` (Postgres + pgvector, FastAPI, Next.js).
- Skema dasar Business, Admin, dan Super Admin, migrasi Alembic, serta Row-Level Security per `business_id`.
- Signup dan login Admin (JWT di FastAPI). Signup otomatis membuat Business baru.
- Seed Super Admin dan Business "Toko Demo" lewat script.
- Halaman login dan signup dashboard (Next.js + Tailwind).

**Selesai kalau:**
- `docker-compose up` menjalankan semua service.
- Admin bisa signup, login, dan melihat halaman dashboard kosong.
- Ada test yang membuktikan Admin Business A tidak bisa membaca data Business B, baik lewat API maupun lewat query langsung dengan RLS aktif.

## ✅ Fase 1 – Knowledge & RAG

- Upload Knowledge berformat PDF, TXT/MD, dan DOCX, lalu chunking dan embedding lewat NVIDIA (`NVIDIAEmbeddings`) ke pgvector.
- Halaman Knowledge di dashboard: upload, daftar, dan hapus.
- Graph LangGraph sederhana: retrieve Knowledge milik Business, lalu jawab. Kalau Knowledge tidak cukup, bot menjawab jujur dan mencatat Unanswered Question.
- Endpoint chat dengan streaming SSE dan penyimpanan Conversation.
- Set uji sekitar 30 pertanyaan untuk Toko Demo (termasuk pertanyaan jebakan) dan script eval.

**Selesai kalau:**
- Bot menjawab FAQ Toko Demo lewat API dengan benar dan tidak mengarang.
- Pertanyaan jebakan tercatat sebagai Unanswered Question.
- Skor eval tercatat di README.

## 🟨 Fase 2 – Katalog Product & Landing Page

- CRUD Product dan import CSV, plus halaman Product di dashboard.
- Landing page fashion Toko Demo (baju, celana, rok, aksesoris pria dan wanita) yang membaca katalog dari API.
- Tool katalog di graph supaya bot bisa mencari Product berdasarkan kategori, ukuran, warna, harga, dan stok.

**Selesai kalau:**
- Bot menjawab pertanyaan kayak "ada rok hitam ukuran M?" dengan data katalog yang akurat.
- Landing page menampilkan Product dari database.

> **Dikunci (2026-12-02):** Fase 2 tidak menerima fitur baru lagi. Yang tersisa hanya perluasan di bawah, perbaikan dari code review, dan rancangan "Product terdekat sesuai budget" (poin 1). Upload gambar Product dipindah ke [Backlog](#backlog); untuk demo, link gambar sudah cukup.

### Perluasan Fase 2 (ditambahkan 2026-12-02): bot menggantikan tugas admin untuk pertanyaan pelanggan

Fase 2 selesai pada 2026-12-01 dengan cakupan di atas. Atas permintaan user, cakupannya diperluas: tujuan produk adalah chatbot yang bisa **menggantikan Admin toko baju dalam menjawab pertanyaan pelanggan**, dengan biaya LLM serendah mungkin. Status Fase 2 kembali 🟨 sampai poin di bawah terpenuhi. Poin "Selesai kalau" Fase 2 yang lama tidak berubah dan tetap harus hijau (regresi).

**Tambahan cakupan:**

1. **Product mirip.** Kalau Product yang ditanyakan tidak dijual (atau tidak ada Variant yang cocok), bot tetap membantu dengan menawarkan Product serupa **dari katalog**: kategori dan gender yang sama, rentang harga yang dekat. Dicari lewat SQL, tanpa panggilan LLM tambahan. Pencatatan `product_not_found` untuk Admin tetap jalan. Kalau jenis Product-nya dijual tetapi tidak ada yang masuk budget atau filter promo (contoh: "kemeja di bawah 100rb", padahal kemeja termurah Rp110.000), bot mengakui itu, lalu menawarkan 1–2 Product **terdekat dengan budget** beserta selisih harganya. Keunggulan Product hanya boleh diambil dari deskripsinya di katalog atau dari Knowledge. Kasus ini bukan `product_not_found`.
2. **Harga Promo per Product.** Product boleh punya harga promo dengan masa berlaku (istilah **Harga Promo** di [GLOSSARY.md](../GLOSSARY.md)). Terlihat di landing page, di dashboard, dan di jawaban bot. Promo yang sudah lewat masa berlakunya tidak pernah disebut. Filter harga pencarian memakai harga yang berlaku.
3. **Promo toko dan voucher** tetap berasal dari Knowledge (misalnya `promo_dan_voucher.md`); bot menjawabnya lewat jalur Knowledge yang sudah ada.
4. **Model LLM yang murah.** Mencoba model yang lebih ringan, memakai pembagian peran: `LLM_MODEL_FAST` (kosong berarti sama dengan `LLM_MODEL`) untuk planner katalog, grader, kondensasi, dan teks penolakan; `LLM_MODEL` tetap untuk jawaban akhir. Eval mencatat jumlah panggilan dan token per pertanyaan, supaya "murah" terukur.

**Asumsi yang dipakai** (user belum menjawab pertanyaan ini secara eksplisit, dan boleh membatalkannya): "diskon" berarti dua hal sekaligus, yaitu Harga Promo per Product yang disimpan di katalog dan promo toko atau voucher dari Knowledge.

**Di luar cakupan (bot menolak dengan sopan dan menawarkan kontak admin, bukan menebak):** status pesanan atau resi, konfirmasi pembayaran, keluhan, proses retur atau refund, dan pembuatan pesanan (checkout). Saran gaya, rekomendasi ukuran dari tubuh pelanggan, dan klaim bahan atau kualitas yang tidak tertulis di Knowledge atau katalog juga tidak dijawab. **Aturan "jawaban hanya dari Knowledge dan katalog" tidak berubah**: menggantikan Admin berarti menjawab lebih banyak hal yang memang tercatat, bukan mengarang lebih banyak.

**Selesai kalau (perluasan):**
- Untuk Product yang tidak dijual, bot menjawab jujur bahwa tidak ada, lalu menawarkan Product serupa yang ada di katalog; bot tidak pernah menawarkan sesuatu di luar katalog, dan pertanyaan itu tetap tercatat `product_not_found`.
- Untuk Product yang dijual tetapi di atas budget, bot menyebut Product terdekat dengan harga yang benar dan tidak mengarang keunggulan yang tidak tertulis.
- Pertanyaan harga promo dijawab dari data katalog dengan harga normal dan harga promo yang benar, dan promo yang kedaluwarsa tidak disebut di API publik, landing page, maupun jawaban bot.
- Produk tanpa Harga Promo tidak membuat bot menyangkal adanya promo toko yang tertulis di Knowledge.
- Pertanyaan di luar cakupan (status pesanan, refund, dan sejenisnya) ditolak dan menawarkan kontak admin, bukan dijawab dengan karangan.
- **Model murah hanya diterima kalau lolos batas yang ditetapkan sebelum pengukuran** (dev split, hold-out lama tidak dipakai): probe tool 100% keputusan benar, akurasi Knowledge 27 dari 28 atau lebih, jebakan 9/9 ditolak dan tercatat, pertanyaan Product (katalog) 19 dari 21 atau lebih, Product tidak dijual 4/4 dan tercatat, 0 error setelah diulang. Peran yang tidak lolos tetap memakai model sekarang. Hasil, jumlah panggilan, dan token per pertanyaan dicatat di [eval-history.md](eval-history.md).
- Setiap endpoint atau tabel baru punya test isolasi Business (RLS aktif dan hanya filter aplikasi), dan semua test hijau.

## ⬜ Fase 3 – Widget (versi ramping)

Widget adalah bagian yang paling terlihat oleh calon klien: gelembung chat di website. Versi ini hanya memuat yang dibutuhkan untuk demo yang aman. Pengaturan tampilan widget dipindah ke [Backlog](#backlog).

- `widget.js` (Preact + Tailwind, build Vite jadi satu file) yang dirender di Shadow DOM.
- Public widget key per Business dan pengecekan allowed domains di backend.
- Visitor ID anonim di localStorage, supaya Conversation tetap nyambung saat Visitor kembali.
- Product card di chat, berisi gambar (dari link yang sudah ada), nama, harga, dan Harga Promo bila berjalan.
- Snippet embed di dashboard yang bisa disalin. Nama bot, sapaan, dan warna memakai nilai bawaan.
- Rate limit pesan per Visitor, supaya demo tidak menghabiskan kuota API NVIDIA gratis.
- Event SSE yang dikirim ke widget tidak memuat data internal seperti id model atau jumlah token.

**Selesai kalau:**
- Chat berjalan di landing page lewat `<script>` tag yang sama persis dengan yang akan dipakai UMKM lain.
- Request dari domain yang tidak terdaftar ditolak.
- Style widget tidak bocor ke halaman host, dan style halaman host tidak bocor ke widget.
- Endpoint publik widget punya test isolasi Business, dan semua test hijau.

## ⬜ Fase 3B – Bahan Portofolio

Garis finish project. Tujuannya: calon klien di Upwork paham nilai project ini dalam 1–2 menit, tanpa harus meng-clone repo.

- Video demo 2–3 menit dalam bahasa Inggris: pertanyaan FAQ, pertanyaan Product (termasuk yang tidak dijual dan yang di atas budget), pertanyaan jebakan yang ditolak, Unanswered Question di dashboard, dan widget di halaman lain.
- Screenshot landing page, widget, dan dashboard Admin.
- README berbahasa Inggris untuk klien: masalah yang dipecahkan, fitur, ringkasan hasil eval (akurasi, jebakan ditolak, biaya per pertanyaan), diagram arsitektur sederhana, dan cara menjalankan. Dokumen internal di `docs/` tetap berbahasa Indonesia.
- Opsional: dataset demo kedua yang bukan fashion (misalnya kedai kopi atau skincare), cukup berupa Knowledge dan katalog, untuk menunjukkan bahwa produknya general. Kalau kategori Product perlu dibuat bebas per Business, ambil item itu dari Backlog dulu.
- Opsional, butuh keputusan user: demo online. Saat ini project sengaja tanpa deploy (lihat Claude.md). Kalau user memilih deploy, aturan itu harus diubah user dulu, dan rate limit serta biaya API harus diperhitungkan.

**Selesai kalau:**
- Video, screenshot, dan README berbahasa Inggris sudah ada di repo atau ditautkan dari README.
- Orang baru bisa menjalankan demo lokal hanya dengan mengikuti README.

## Fase opsional (di luar target portofolio)

Fase 4–6 tetap dicatat sebagai arah produk, tetapi **tidak** dikerjakan kecuali user memintanya setelah Fase 3B selesai. Kalau ada yang diambil, yang paling bernilai untuk portofolio adalah Fase 4 versi kecil: bot mencatat kontak Visitor yang berminat sebagai Lead (tanpa Google Sign-In), sehingga demo bisa bercerita "chatbot yang menghasilkan penjualan".

## ⬜ Fase 4 – Kualifikasi Lead (opsional)

- Node deteksi minat di graph: output terstruktur berisi Product yang diminati dan Interest Level (cold/warm/hot), berdasarkan sinyal yang ditulis di prompt.
- Prospect tercipta otomatis begitu minat terdeteksi.
- Tawaran kontak via WhatsApp/email muncul satu kali per Conversation ketika Interest Level mencapai warm atau hot. Visitor juga bisa memberi kontak kapan saja.
- Google Sign-In untuk Visitor Account (per Business), dan riwayat anonim digabung ke akun saat Visitor login.
- Prospect naik menjadi Lead begitu kontaknya diketahui.

**Selesai kalau:**
- Percakapan uji menghasilkan Prospect atau Lead dengan Product dan Interest Level yang benar.
- Visitor yang login tanpa menunjukkan minat tidak menjadi Lead.

## ⬜ Fase 5 – Dashboard Lead (opsional)

- Daftar dan detail Lead: kontak, Product yang diminati, Interest Level, ringkasan percakapan dari LLM, transkrip, dan waktu terakhir aktif.
- Follow-up Status: baru → dihubungi → closing / batal.
- Analitik: funnel Visitor → Prospect → Lead dan Product yang paling banyak diminati.
- Daftar Unanswered Question.

**Selesai kalau:**
- Admin bisa mengelola sebuah Lead dari baru sampai closing.
- Angka analitik cocok dengan data di database.

## ⬜ Fase 6 – Super Admin & Kuota (opsional)

- Dashboard Super Admin: daftar Business, suspend dan aktifkan, statistik pemakaian (chat, token, jumlah Lead).
- Kuota pesan harian per Business yang bisa diubah Super Admin.

README, diagram arsitektur, dan video demo dipindah ke Fase 3B.

**Selesai kalau:**
- Business yang di-suspend atau kehabisan kuota tidak bisa dipakai chat, dan widget menampilkan pesan yang sopan.
- Super Admin tidak punya jalur apa pun untuk membaca Conversation atau Lead (lihat ADR 0003).

## Backlog

Ide yang sudah dibahas tetapi tidak dibutuhkan untuk garis finish portofolio. Dikerjakan hanya kalau user memintanya.

- **Upload gambar Product (JPEG, PNG, WebP), bukan hanya link.** Rancangan yang sudah dibahas:
  - file disimpan di volume Docker per `business_id` dan disajikan lewat endpoint publik backend (misalnya `/public/media/...`), supaya bisa dipakai landing page dan widget;
  - isi file dicek dan disimpan ulang dengan Pillow (misalnya sebagai WebP), sehingga EXIF ikut terbuang;
  - SVG ditolak, ukuran file dibatasi, dan nama file dibuat server (UUID);
  - file lama dihapus saat Product dihapus atau gambarnya diganti;
  - test isolasi Business, dan keputusan penyimpanannya dicatat sebagai ADR baru;
  - import CSV tetap memakai link.
- **Kategori Product bebas per Business.** Saat ini kategori (`baju/celana/rok/aksesoris`) dan gender di-hardcode di CHECK constraint migrasi, sehingga katalog hanya cocok untuk toko baju. Dibutuhkan kalau dataset demo kedua di Fase 3B bukan fashion.
- **Pengaturan tampilan widget:** nama bot, sapaan pembuka, dan warna, yang bisa diatur Admin di dashboard.
- **Google Sign-In untuk Visitor Account** (bagian dari Fase 4 versi penuh).
- **Upload massal gambar** lewat ZIP bersama CSV.
