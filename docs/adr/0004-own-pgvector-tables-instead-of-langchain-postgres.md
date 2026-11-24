# Tabel pgvector milik sendiri, bukan `langchain-postgres`

Knowledge disimpan di tabel `knowledge` dan `knowledge_chunk` yang kita definisikan sendiri (kolom `embedding vector(N)`, `business_id`, RLS), diakses lewat SQLAlchemy dengan operator pgvector. Kita tidak memakai `PGVector` dari `langchain-postgres`. LangChain tetap dipakai untuk splitter, model embedding/chat, dan LangGraph untuk alur bot. Alasannya: skema bawaan `langchain-postgres` (`langchain_pg_collection`, `langchain_pg_embedding`) tidak punya kolom `business_id`, sehingga RLS dan FK komposit yang menjaga isolasi antar Business (ADR 0001) tidak bisa dipasang tanpa menambal skema pihak ketiga.

## Considered Options

- **`langchain-postgres` `PGVector`**: lebih sedikit kode, tetapi isolasi Business harus dipaksakan lewat metadata filter di aplikasi saja. Satu filter yang terlewat berarti kebocoran data antar Business, dan RLS tidak bisa menjadi pengaman kedua.

## Consequences

- Pencarian vektor ditulis sendiri (`app/knowledge/retrieval.py`) dan memfilter `business_id` secara eksplisit.
- Memakai pemindaian eksak (tanpa indeks HNSW): indeks HNSW biasa mem-filter setelah pencarian, sehingga satu Business bisa menerima hasil kurang dari k atau kosong. Pertimbangkan `hnsw.iterative_scan` bila data membesar.
- Lebar kolom `embedding` terikat pada `EMBEDDING_DIM` di `app/config.py`. Mengganti model embedding berarti migrasi kolom dan embed ulang semua Knowledge.
