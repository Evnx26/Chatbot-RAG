# Code Review Fase 0

Tanggal: 2026-11-23. Titik pembanding: commit `48dda12` (first commit). Review dua sumbu: **Standards** (CLAUDE.md, GLOSSARY.md, ADR, `frontend/AGENTS.md`) dan **Spec** (Fase 0 di `docs/PHASES.md`). Hasil test saat review: `uv run pytest` 20 passed.

`Claude.md` sengaja tidak di-commit (ada di `.gitignore`), jadi itu bukan temuan.

## Prioritas 1: wajib diperbaiki

### 1. Istilah _Avoid_ "Tenant" dipakai di kode dan objek DB

GLOSSARY: Business, _Avoid_: Tenant. CLAUDE.md: pakai istilah GLOSSARY persis di kode dan nama tabel.

- `backend/app/db.py:22` `set_tenant`, `backend/app/db.py:42` `tenant_session`
- `backend/app/deps.py:48` `get_tenant_db`
- `backend/alembic/versions/0001_initial_schema.py:19` `TENANT_ISOLATION_PREDICATE`, `:22` `enable_tenant_rls`, `:28` policy `tenant_isolation`
- `backend/tests/test_rls.py:14` `_set_tenant`, dan nama-nama test yang memakai `tenant`

Usulan nama: `set_business_context`, `business_session`, `get_business_db`, `enable_business_rls`, policy `business_isolation`. Karena nama policy ada di migrasi, ubah langsung di `0001` (belum ada data produksi) lalu buat ulang database dev/test.

### 2. Query hanya mengandalkan RLS, tanpa filter `business_id`

CLAUDE.md dan ADR 0001: setiap query memfilter `business_id`, RLS adalah pengaman **kedua**.

- `backend/app/routers/admins.py:20-22` `list_admins` memakai `select(Admin)` tanpa filter, dan docstring-nya bilang ini disengaja.
- `backend/app/routers/admins.py:29` `get_admin` memakai `session.get(Admin, admin_id)` tanpa cek `business_id`.
- `backend/app/deps.py:62` `get_current_admin` juga sama.

Perbaikan: tambahkan `.where(Admin.business_id == auth.business_id)`, atau bandingkan `admin.business_id` dengan `auth.business_id` setelah `get`. Perbarui docstring. Sebaiknya ada test yang membuktikan filter aplikasi bekerja walau RLS dinonaktifkan (misalnya dijalankan sebagai owner), supaya kedua lapis benar-benar teruji terpisah.

## Prioritas 2: implementasi tampak salah (Spec)

1. **Signup** (`backend/app/routers/auth.py:48-50`): semua `IntegrityError` dilaporkan sebagai "Email sudah terdaftar", termasuk kalau yang bentrok slug. Bedakan berdasarkan nama constraint (`uq_admin_email_lower`), atau retry slug.
2. **Seed** (`backend/app/seed.py`): kalau email demo sudah dipakai signup di Business lain, seed diam-diam membiarkan Toko Demo tanpa Admin. Gagal dengan jelas kalau Admin dengan email itu ada di Business lain.
3. **JWT secret** (`backend/app/config.py:34`): `.env.example` meminta minimal 32 karakter, tapi `require()` hanya mengecek tidak kosong. Validasi panjang `JWT_SECRET`.
4. **Dashboard tanpa login**: `GET /dashboard` mengembalikan HTTP 200 dengan `NEXT_REDIRECT` yang di-stream (karena di dalam `<Suspense>`), bukan 307, jadi redirect-nya bergantung pada JS klien. Pertimbangkan cek cookie lebih awal (proxy/middleware sesuai dokumentasi Next.js di `node_modules/next/dist/docs/`) supaya tanpa cookie langsung 307.
5. **Role `app_user`** hanya dibuat oleh `db/init/01-app-role.sh`, yang jalan saat volume `pgdata` pertama kali dibuat. Dengan volume lama, `GRANT ... TO app_user` di migrasi gagal. Minimal tulis di README (`docker compose down -v`), atau buat role secara idempotent.
6. **Nama test** `test_tenant_a_cannot_update_or_delete_b` (`backend/tests/test_rls.py:88`) tidak menguji DELETE. Ganti nama (sekalian hilangkan "tenant"), atau tambah assertion bahwa DELETE ditolak.

## Prioritas 3: judgement call dan code smell (opsional)

- Komentar `0001_initial_schema.py:17` usang (menyebut daftar tabel yang tidak ada).
- `/auth/me` belum punya test lintas Business sendiri.
- **Duplicated Code**: `tests/test_rls.py:14-17` menulis ulang `set_config('app.current_business_id', ...)`, sebaiknya pakai fungsi dari `app/db.py`. Di `frontend/src/app/actions.ts`, login dan signup mengulang cascade status dan `setSession` lalu `redirect("/dashboard")`.
- **Primitive Obsession**: role berupa string `ROLE_ADMIN = "admin"` (`backend/app/security.py:14`). Jadikan enum sebelum `super_admin` masuk di Fase 6.
- **Data Clumps**: `(admin_id, business_id)` selalu berpasangan. `create_access_token` bisa menerima `AuthContext`.
- **Mysterious Name**: `text()` di `actions.ts:13` (lebih jelas `field()`), type `Me` di `lib/auth.ts:6` (lebih jelas `CurrentAdmin`), claim JWT `bid`.
- **Speculative Generality**: `COOKIE_SECURE` di `frontend/src/lib/session.ts:26` tidak ada di `.env.example` maupun compose.
- Bahasa komentar dan docstring Indonesia, sedangkan CLAUDE.md bilang kode berbahasa Inggris. Perlu diputuskan apakah "kode" termasuk komentar.

## Scope creep (tidak perlu diubah)

`GET /admins` dan `GET /admins/{id}` tidak diminta spec, tapi berguna sebagai target test isolasi API. Route `session-expired`, penyamaan waktu respons login, dan `cacheComponents`/`partialPrefetching` juga di luar spec tapi wajar.

## Yang sudah benar

- Backend terhubung sebagai `app_user` (NOSUPERUSER, NOBYPASSRLS, bukan pemilik tabel). RLS ENABLE + FORCE, dan fail closed saat konteks kosong.
- Konteks Business dipasang dengan `set_config(..., true)`, jadi hanya berlaku per transaksi dan tidak bocor lewat pool. Ada test-nya.
- Test isolasi berjalan sebagai `app_user`, lewat API maupun query langsung, plus canary role dan guard FORCE RLS untuk semua tabel ber-`business_id`.
- Super Admin punya tabel sendiri tanpa `business_id`, dan `app_user` tidak punya hak apa pun ke tabel itu (ADR 0003).
- JWT memakai HS256 yang dipin, `exp` wajib, dan secret dari env.
