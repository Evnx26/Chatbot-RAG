import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";
import { backendFetch } from "@/lib/api";
import { requireSessionToken } from "@/lib/auth";
import { formatRupiah, totalStock, type Product } from "@/lib/products";
import { DeleteProduct } from "./delete-button";
import { ImportForm } from "./import-form";

export const metadata = { title: "Product · Chatbot RAG UMKM" };

export default function ProductsPage() {
  return (
    <div className="mx-auto w-full max-w-4xl space-y-8">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold tracking-tight">Product</h1>
          <p className="mt-1 text-sm text-foreground/60">
            Katalog yang dipakai landing page dan chatbot. Harga, stok, dan detail Variant selalu
            dibaca dari sini.
          </p>
        </div>
        <Link
          href="/dashboard/products/new"
          className="shrink-0 rounded-lg bg-foreground px-4 py-2 text-sm font-medium text-background transition hover:opacity-90"
        >
          Tambah Product
        </Link>
      </div>
      <ImportForm />
      {/* Reading the session is request-time data, so the list sits inside <Suspense>. */}
      <Suspense fallback={<p className="text-sm text-foreground/60">Memuat daftar…</p>}>
        <ProductList />
      </Suspense>
    </div>
  );
}

async function ProductList() {
  const token = await requireSessionToken();
  const res = await backendFetch("/products", { token });
  if (res.status === 401) redirect("/session-expired");
  if (!res.ok) throw new Error(`Backend /products gagal: ${res.status}`);
  const items: Product[] = await res.json();

  if (items.length === 0) {
    return (
      <p className="rounded-lg border border-dashed border-foreground/20 px-4 py-8 text-center text-sm text-foreground/60">
        Belum ada Product. Tambahkan satu di atas, atau impor dari CSV.
      </p>
    );
  }

  return (
    <div className="overflow-x-auto rounded-lg border border-foreground/10">
      <table className="w-full text-left text-sm">
        <thead className="border-b border-foreground/10 text-xs text-foreground/60">
          <tr>
            <th className="px-4 py-2.5 font-medium">Nama</th>
            <th className="px-4 py-2.5 font-medium">Kategori</th>
            <th className="px-4 py-2.5 font-medium">Harga</th>
            <th className="px-4 py-2.5 text-right font-medium">Variant</th>
            <th className="px-4 py-2.5 text-right font-medium">Total stok</th>
            <th className="px-4 py-2.5 font-medium">Status</th>
            <th className="px-4 py-2.5" />
          </tr>
        </thead>
        <tbody className="divide-y divide-foreground/10">
          {items.map((item) => (
            <tr key={item.id}>
              <td className="px-4 py-3 font-medium">
                <Link href={`/dashboard/products/${item.id}`} className="hover:underline">
                  {item.name}
                </Link>
              </td>
              <td className="px-4 py-3 text-foreground/70">
                {item.category} · {item.gender}
              </td>
              <td className="px-4 py-3">{formatRupiah(item.price)}</td>
              <td className="px-4 py-3 text-right">{item.variants.length}</td>
              <td className="px-4 py-3 text-right">{totalStock(item.variants)}</td>
              <td className="px-4 py-3">
                <span
                  className={
                    item.is_active
                      ? "rounded-full bg-green-500/10 px-2 py-0.5 text-xs text-green-700 dark:text-green-400"
                      : "rounded-full bg-foreground/10 px-2 py-0.5 text-xs text-foreground/60"
                  }
                >
                  {item.is_active ? "Tampil" : "Disembunyikan"}
                </span>
              </td>
              <td className="px-4 py-3">
                <div className="flex items-start justify-end gap-2">
                  <Link
                    href={`/dashboard/products/${item.id}`}
                    className="rounded-lg border border-foreground/20 px-2.5 py-1 text-xs transition hover:bg-foreground/5"
                  >
                    Ubah
                  </Link>
                  <DeleteProduct id={item.id} name={item.name} />
                </div>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
