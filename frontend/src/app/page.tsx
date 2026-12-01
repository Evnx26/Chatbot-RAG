import Link from "next/link";
import { Suspense } from "react";
import { ProductCard } from "@/components/product-card";
import { backendFetch } from "@/lib/api";
import { CATEGORIES, GENDERS, type PublicProduct } from "@/lib/products";

// The demo shop whose catalog this page shows (created by the backend seed).
const SHOP_SLUG = process.env.DEMO_BUSINESS_SLUG ?? "toko-demo";

export const metadata = {
  title: "Toko Demo · Fashion harian",
  description: "Baju, celana, rok, dan aksesoris untuk pria dan wanita.",
};

type Filters = { kategori?: string; gender?: string };

function href(filters: Filters): string {
  const query = new URLSearchParams();
  if (filters.kategori) query.set("kategori", filters.kategori);
  if (filters.gender) query.set("gender", filters.gender);
  const text = query.toString();
  return text ? `/?${text}#koleksi` : "/#koleksi";
}

export default function Home({ searchParams }: PageProps<"/">) {
  return (
    <div className="flex flex-1 flex-col">
      <header className="flex items-center justify-between border-b border-foreground/10 px-6 py-4">
        <span className="text-lg font-semibold tracking-tight">Toko Demo</span>
        <nav className="flex gap-4 text-sm">
          <a href="#koleksi" className="hover:underline">
            Koleksi
          </a>
          <Link href="/login" className="hover:underline">
            Masuk
          </Link>
        </nav>
      </header>

      <section className="px-6 py-16 text-center sm:py-24">
        <h1 className="mx-auto max-w-2xl text-3xl font-semibold tracking-tight sm:text-5xl">
          Pakaian yang nyaman untuk setiap hari
        </h1>
        <p className="mx-auto mt-4 max-w-xl text-sm text-foreground/70 sm:text-base">
          Baju, celana, rok, dan aksesoris untuk pria dan wanita. Harga dan ketersediaan di bawah
          ini selalu mengikuti stok terbaru.
        </p>
        <a
          href="#koleksi"
          className="mt-8 inline-block rounded-lg bg-foreground px-5 py-2.5 text-sm font-medium text-background transition hover:opacity-90"
        >
          Lihat koleksi
        </a>
      </section>

      <section id="koleksi" className="mx-auto w-full max-w-6xl scroll-mt-4 px-6 pb-16">
        {/* searchParams is request-time data, so everything that reads it sits inside <Suspense>. */}
        <Suspense fallback={<p className="text-sm text-foreground/60">Memuat koleksi…</p>}>
          <Collection searchParams={searchParams} />
        </Suspense>
      </section>

      <footer className="mt-auto border-t border-foreground/10 px-6 py-6 text-center text-xs text-foreground/60">
        Toko Demo adalah contoh Business pada platform chatbot UMKM.{" "}
        <Link href="/login" className="underline">
          Masuk ke dashboard
        </Link>
      </footer>
    </div>
  );
}

function FilterRow({
  label,
  options,
  current,
  build,
}: {
  label: string;
  options: readonly string[];
  current: string | undefined;
  build: (value: string | undefined) => string;
}) {
  const chip = (active: boolean) =>
    `rounded-full border px-3 py-1 text-sm transition ${
      active ? "border-foreground bg-foreground text-background" : "border-foreground/20 hover:bg-foreground/5"
    }`;
  return (
    <div className="flex flex-wrap items-center gap-2" role="group" aria-label={label}>
      <span className="mr-1 text-xs text-foreground/60">{label}</span>
      <Link href={build(undefined)} className={chip(!current)} aria-current={!current ? "true" : undefined}>
        Semua
      </Link>
      {options.map((option) => (
        <Link
          key={option}
          href={build(option)}
          className={chip(current === option)}
          aria-current={current === option ? "true" : undefined}
        >
          {option}
        </Link>
      ))}
    </div>
  );
}

async function Collection({ searchParams }: { searchParams: PageProps<"/">["searchParams"] }) {
  const raw = await searchParams;
  const pick = (value: string | string[] | undefined) => (Array.isArray(value) ? value[0] : value);
  // Only known values reach the backend; anything else is treated as "all".
  const kategori = (CATEGORIES as readonly string[]).includes(pick(raw.kategori) ?? "") ? pick(raw.kategori) : undefined;
  const gender = (GENDERS as readonly string[]).includes(pick(raw.gender) ?? "") ? pick(raw.gender) : undefined;

  const query = new URLSearchParams();
  if (kategori) query.set("category", kategori);
  if (gender) query.set("gender", gender);

  let products: PublicProduct[] | null = null;
  try {
    const res = await backendFetch(`/public/businesses/${SHOP_SLUG}/products?${query}`);
    if (res.ok) products = await res.json();
  } catch {
    // the backend is unreachable: handled below
  }

  return (
    <>
      <div className="mb-8 space-y-3">
        <h2 className="text-xl font-semibold tracking-tight">Koleksi</h2>
        <FilterRow
          label="Kategori"
          options={CATEGORIES}
          current={kategori}
          build={(value) => href({ kategori: value, gender })}
        />
        <FilterRow
          label="Untuk"
          options={["pria", "wanita"]}
          current={gender}
          build={(value) => href({ kategori, gender: value })}
        />
      </div>
      {products === null ? (
        <p className="rounded-lg border border-dashed border-foreground/20 px-4 py-10 text-center text-sm text-foreground/60">
          Koleksi belum bisa dimuat. Coba lagi sebentar lagi.
        </p>
      ) : products.length === 0 ? (
        <p className="rounded-lg border border-dashed border-foreground/20 px-4 py-10 text-center text-sm text-foreground/60">
          Belum ada Product untuk pilihan ini.
        </p>
      ) : (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
          {products.map((product) => (
            <ProductCard key={product.slug} product={product} />
          ))}
        </div>
      )}
    </>
  );
}
