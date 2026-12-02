import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { Suspense } from "react";
import { backendFetch } from "@/lib/api";
import { requireSessionToken } from "@/lib/auth";
import type { Product } from "@/lib/products";
import { ProductForm } from "../product-form";

export const metadata = { title: "Ubah Product · Chatbot RAG UMKM" };

export default function EditProductPage({ params }: PageProps<"/dashboard/products/[id]">) {
  return (
    <div className="max-w-3xl space-y-8">
      <div>
        <Link
          href="/dashboard/products"
          className="inline-flex items-center gap-2 rounded-sm text-sm text-fg-2 transition-colors hover:text-fg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          <ArrowLeft aria-hidden size={16} strokeWidth={1.5} />
          Semua Product
        </Link>
        <h1 className="mt-4 text-2xl leading-tight font-medium text-fg">Ubah Product</h1>
      </div>
      {/* Route params and the session are request-time data, so they are read inside <Suspense>. */}
      <Suspense fallback={<p className="text-sm text-fg-2">Memuat Product…</p>}>
        <Editor params={params} />
      </Suspense>
    </div>
  );
}

async function Editor({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const token = await requireSessionToken();
  const res = await backendFetch(`/products/${encodeURIComponent(id)}`, { token });
  if (res.status === 401) redirect("/session-expired");
  // A malformed id (422) and another Business's Product (404) both read as "not found".
  if (res.status === 404 || res.status === 422) notFound();
  if (!res.ok) throw new Error(`Backend /products/${id} gagal: ${res.status}`);
  const product: Product = await res.json();

  return (
    <ProductForm
      productId={product.id}
      initial={{
        name: product.name,
        category: product.category,
        gender: product.gender,
        price: String(product.price),
        description: product.description,
        image_url: product.image_url ?? "",
        is_active: product.is_active,
        variants: product.variants.map((v) => ({ color: v.color, size: v.size, stock: String(v.stock) })),
      }}
    />
  );
}
