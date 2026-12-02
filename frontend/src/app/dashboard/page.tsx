import { ArrowUpRight } from "lucide-react";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense, type ReactNode } from "react";
import { Card, PageHeader, ReadDot } from "@/components/ui";
import { backendFetch } from "@/lib/api";
import { requireSessionToken } from "@/lib/auth";
import { formatCount, formatSize, type Knowledge } from "@/lib/knowledge";
import { swatch, totalStock, type Product } from "@/lib/products";

export const metadata = { title: "Ringkasan · Chatbot RAG UMKM" };

export default function DashboardPage() {
  return (
    <div className="space-y-8">
      <PageHeader
        title="Ringkasan"
        description="Semua yang dibaca chatbot saat menjawab Visitor: isi Knowledge dan katalog Product. Lead akan tampil di sini setelah fitur kualifikasi Lead selesai."
      />
      {/* Reading the session is request-time data, so it must sit inside <Suspense>. */}
      <Suspense fallback={<p className="text-sm text-fg-2">Memuat ringkasan…</p>}>
        <Overview />
      </Suspense>
    </div>
  );
}

async function fetchList<T>(path: string, token: string): Promise<T[]> {
  const res = await backendFetch(path, { token });
  if (res.status === 401) redirect("/session-expired");
  if (!res.ok) throw new Error(`Backend ${path} gagal: ${res.status}`);
  return res.json();
}

type ColorStock = { color: string; stock: number; products: number };

// Stock per Variant color across the whole catalog, most stocked first.
function stockByColor(products: Product[]): ColorStock[] {
  const byColor = new Map<string, { stock: number; products: Set<string> }>();
  for (const product of products) {
    for (const variant of product.variants) {
      const color = variant.color.trim().toLowerCase();
      const entry = byColor.get(color) ?? { stock: 0, products: new Set() };
      entry.stock += variant.stock;
      entry.products.add(product.id);
      byColor.set(color, entry);
    }
  }
  return [...byColor.entries()]
    .map(([color, { stock, products }]) => ({ color, stock, products: products.size }))
    .sort((a, b) => b.stock - a.stock || a.color.localeCompare(b.color));
}

async function Overview() {
  const token = await requireSessionToken();
  const [knowledge, products] = await Promise.all([
    fetchList<Knowledge>("/knowledge", token),
    fetchList<Product>("/products", token),
  ]);

  const chunks = knowledge.reduce((sum, k) => sum + k.chunk_count, 0);
  const shown = products.filter((p) => p.is_active).length;
  const variants = products.reduce((sum, p) => sum + p.variants.length, 0);
  const stock = products.reduce((sum, p) => sum + totalStock(p.variants), 0);
  const ranked = [...knowledge].sort((a, b) => b.chunk_count - a.chunk_count);
  const maxChunks = ranked[0]?.chunk_count ?? 0;
  const colors = stockByColor(products);
  const maxColorStock = colors[0]?.stock ?? 0;

  return (
    <div className="rise-in space-y-6">
      <div className="grid gap-4 sm:grid-cols-3">
        <Stat href="/dashboard/knowledge" label="Knowledge" figure={formatCount(knowledge.length)} unit="file">
          {formatCount(chunks)} bagian terindeks
        </Stat>
        <Stat href="/dashboard/products" label="Product tampil" figure={formatCount(shown)} unit={`dari ${formatCount(products.length)}`}>
          {formatCount(products.length - shown)} disembunyikan dari chatbot
        </Stat>
        <Stat href="/dashboard/products" label="Variant" figure={formatCount(variants)}>
          {formatCount(stock)} stok total
        </Stat>
      </div>

      <div className="grid gap-6 lg:grid-cols-[minmax(0,5fr)_minmax(0,3fr)]">
        <Card className="p-6">
          <SectionTitle title="Knowledge yang dibaca chatbot" meta="bagian per file" />
          {ranked.length === 0 ? (
            <EmptyHint href="/dashboard/knowledge" action="Unggah Knowledge">
              Unggah FAQ, ongkir, retur, dan panduan ukuran untuk chatbot.
            </EmptyHint>
          ) : (
            <ul className="mt-6 space-y-4">
              {ranked.slice(0, 8).map((item) => (
                <li key={item.id}>
                  <div className="flex items-baseline justify-between gap-4 text-sm">
                    <span className="flex min-w-0 items-center gap-2">
                      <ReadDot read />
                      <span className="truncate text-fg">{item.filename}</span>
                    </span>
                    <span className="shrink-0 font-mono text-xs text-fg-3 tabular-nums">
                      {formatCount(item.chunk_count)} · {formatSize(item.byte_size)}
                    </span>
                  </div>
                  <div className="mt-2 ml-4 h-1 rounded-full bg-fg/5">
                    <div
                      className="h-1 rounded-full bg-fg-3/60"
                      style={{ width: `${maxChunks ? Math.max(2, (item.chunk_count / maxChunks) * 100) : 0}%` }}
                    />
                  </div>
                </li>
              ))}
            </ul>
          )}
          {ranked.length > 8 && (
            <Link href="/dashboard/knowledge" className="mt-6 inline-block text-sm text-fg-2 hover:text-fg">
              {formatCount(ranked.length - 8)} file lainnya
            </Link>
          )}
        </Card>

        <Card className="p-6">
          <SectionTitle title="Stok per warna" meta="semua Variant" />
          {colors.length === 0 ? (
            <EmptyHint href="/dashboard/products" action="Tambah Product">
              Kelola katalog baju, celana, rok, dan aksesoris beserta Variant dan stoknya.
            </EmptyHint>
          ) : (
            <ul className="mt-6 space-y-3">
              {colors.slice(0, 8).map((c) => (
                <li key={c.color} className="grid grid-cols-[20px_minmax(0,1fr)_auto] items-center gap-3 text-sm">
                  <span
                    aria-hidden
                    className="size-5 rounded-md shadow-[inset_0_0_0_1px_rgb(0_0_0/0.12),inset_0_1px_0_rgb(255_255_255/0.25)]"
                    style={{ backgroundColor: swatch(c.color) }}
                  />
                  <span className="min-w-0">
                    <span className="block truncate text-fg capitalize">{c.color}</span>
                    <span className="mt-1 block h-1 rounded-full bg-fg/5">
                      <span
                        className="block h-1 rounded-full"
                        style={{
                          width: `${maxColorStock ? Math.max(2, (c.stock / maxColorStock) * 100) : 0}%`,
                          backgroundColor: swatch(c.color),
                          boxShadow: "inset 0 0 0 1px rgb(0 0 0 / 0.08)",
                        }}
                      />
                    </span>
                  </span>
                  <span className="font-mono text-xs text-fg-3 tabular-nums">{formatCount(c.stock)}</span>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  );
}

function Stat({
  href,
  label,
  figure,
  unit,
  children,
}: {
  href: string;
  label: string;
  figure: string;
  unit?: string;
  children: ReactNode;
}) {
  return (
    <Link
      href={href}
      className="group rounded-xl border border-line bg-surface p-5 transition-colors duration-150 ease-out outline-none hover:border-line-strong focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
    >
      <span className="flex items-center justify-between text-sm text-fg-2">
        {label}
        <ArrowUpRight
          aria-hidden
          size={16}
          strokeWidth={1.5}
          className="text-fg-3 opacity-0 transition-opacity duration-150 group-hover:opacity-100 group-focus-visible:opacity-100"
        />
      </span>
      <span className="mt-3 flex items-baseline gap-2">
        <span className="text-3xl leading-none font-medium text-fg tabular-nums">{figure}</span>
        {unit && <span className="text-sm text-fg-3">{unit}</span>}
      </span>
      <span className="mt-3 block text-xs text-fg-3">{children}</span>
    </Link>
  );
}

function SectionTitle({ title, meta }: { title: string; meta: string }) {
  return (
    <div className="flex items-baseline justify-between gap-4">
      <h2 className="text-sm font-medium text-fg">{title}</h2>
      <span className="text-xs text-fg-3">{meta}</span>
    </div>
  );
}

function EmptyHint({ href, action, children }: { href: string; action: string; children: ReactNode }) {
  return (
    <div className="mt-6 max-w-sm">
      <p className="text-sm text-fg-2">{children}</p>
      <Link href={href} className="mt-3 inline-block text-sm font-medium text-fg underline decoration-line-strong underline-offset-4 hover:decoration-fg">
        {action}
      </Link>
    </div>
  );
}
