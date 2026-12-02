import { Plus } from "lucide-react";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";
import { buttonPrimary, buttonRow, Card, EmptyState, PageHeader, ReadDot } from "@/components/ui";
import { backendFetch } from "@/lib/api";
import { requireSessionToken } from "@/lib/auth";
import { formatCount } from "@/lib/knowledge";
import { formatRupiah, swatch, totalStock, type Product } from "@/lib/products";
import { DeleteProduct } from "./delete-button";
import { ImportForm } from "./import-form";

export const metadata = { title: "Product · Chatbot RAG UMKM" };

export default function ProductsPage() {
  return (
    <div className="space-y-8">
      <PageHeader
        title="Product"
        description="Katalog yang dipakai landing page dan chatbot. Harga, stok, dan detail Variant selalu dibaca dari sini."
        action={
          <Link href="/dashboard/products/new" className={buttonPrimary}>
            <Plus aria-hidden size={16} strokeWidth={1.5} />
            Tambah Product
          </Link>
        }
      />
      <ImportForm />
      {/* Reading the session is request-time data, so the list sits inside <Suspense>. */}
      <Suspense fallback={<p className="text-sm text-fg-2">Memuat daftar…</p>}>
        <ProductList />
      </Suspense>
    </div>
  );
}

const MAX_SWATCHES = 5;

function Thumbnail({ product }: { product: Product }) {
  if (product.image_url) {
    // eslint-disable-next-line @next/next/no-img-element -- Admin-supplied URLs on unknown hosts
    return <img src={product.image_url} alt="" className="h-12 w-10 shrink-0 rounded-md bg-raised object-cover" loading="lazy" />;
  }
  // No image yet: the first letter on a tile tinted with the Product's first color, as on the landing page.
  const lead = product.variants[0]?.color;
  return (
    <span
      aria-hidden
      className="flex h-12 w-10 shrink-0 items-center justify-center rounded-md bg-raised text-sm font-medium text-fg-3"
      style={lead ? { backgroundColor: `${swatch(lead)}26` } : undefined}
    >
      {product.name.charAt(0)}
    </span>
  );
}

function Swatches({ product }: { product: Product }) {
  const colors = [...new Set(product.variants.map((v) => v.color.trim().toLowerCase()))];
  if (colors.length === 0) return <span className="text-fg-3">–</span>;
  return (
    <span className="flex items-center gap-1">
      <ul className="flex items-center gap-1" aria-label="Warna">
        {colors.slice(0, MAX_SWATCHES).map((color) => (
          <li
            key={color}
            title={color}
            className="size-4 rounded-full shadow-[inset_0_0_0_1px_rgb(0_0_0/0.14),inset_0_1px_0_rgb(255_255_255/0.25)]"
            style={{ backgroundColor: swatch(color) }}
          >
            <span className="sr-only">{color}</span>
          </li>
        ))}
      </ul>
      {colors.length > MAX_SWATCHES && (
        <span className="ml-1 font-mono text-xs text-fg-3">+{colors.length - MAX_SWATCHES}</span>
      )}
    </span>
  );
}

async function ProductList() {
  const token = await requireSessionToken();
  const res = await backendFetch("/products", { token });
  if (res.status === 401) redirect("/session-expired");
  if (!res.ok) throw new Error(`Backend /products gagal: ${res.status}`);
  const items: Product[] = await res.json();

  if (items.length === 0) {
    return <EmptyState>Belum ada Product. Tambahkan satu, atau impor dari CSV.</EmptyState>;
  }

  return (
    <Card className="rise-in overflow-x-auto">
      <table className="w-full min-w-[860px] text-left text-sm">
        <thead className="border-b border-line text-xs text-fg-3">
          <tr>
            <th className="h-10 px-5 font-normal">Nama</th>
            <th className="h-10 px-4 font-normal">Warna</th>
            <th className="h-10 px-4 text-right font-normal">Harga</th>
            <th className="h-10 px-4 text-right font-normal">Variant</th>
            <th className="h-10 px-4 text-right font-normal">Total stok</th>
            <th className="h-10 px-4 font-normal">Status</th>
            <th className="h-10 px-5">
              <span className="sr-only">Aksi</span>
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-line">
          {items.map((item) => {
            const stock = totalStock(item.variants);
            return (
              <tr key={item.id} className="transition-colors duration-150 hover:bg-fg/[0.02]">
                <td className="px-5 py-3">
                  <div className="flex items-center gap-3">
                    <Thumbnail product={item} />
                    <div className="min-w-0">
                      <Link
                        href={`/dashboard/products/${item.id}`}
                        className="rounded-sm text-fg outline-none hover:underline hover:underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
                      >
                        {item.name}
                      </Link>
                      <p className="mt-1 text-xs text-fg-3 capitalize">
                        {item.category} · {item.gender}
                      </p>
                    </div>
                  </div>
                </td>
                <td className="px-4 py-3">
                  <Swatches product={item} />
                </td>
                <td className="px-4 py-3 text-right text-fg tabular-nums">{formatRupiah(item.price)}</td>
                <td className="px-4 py-3 text-right text-fg-2 tabular-nums">{formatCount(item.variants.length)}</td>
                <td className={`px-4 py-3 text-right tabular-nums ${stock === 0 ? "text-negative" : "text-fg-2"}`}>
                  {formatCount(stock)}
                </td>
                <td className="px-4 py-3">
                  <ReadDot read={item.is_active} label={item.is_active ? "Tampil" : "Disembunyikan"} />
                </td>
                <td className="px-5 py-3">
                  <div className="flex items-start justify-end gap-2">
                    <Link href={`/dashboard/products/${item.id}`} className={buttonRow}>
                      Ubah
                    </Link>
                    <DeleteProduct id={item.id} name={item.name} />
                  </div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </Card>
  );
}
