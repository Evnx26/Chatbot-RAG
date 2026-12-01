import Link from "next/link";
import { Suspense } from "react";
import { getCurrentAdmin } from "@/lib/auth";

export const metadata = { title: "Dashboard · Chatbot RAG UMKM" };

export default function DashboardPage() {
  // Reading the session is request-time data, so it must sit inside <Suspense>.
  return (
    <Suspense fallback={<p className="text-sm text-foreground/60">Memuat dashboard…</p>}>
      <Welcome />
    </Suspense>
  );
}

async function Welcome() {
  const { admin } = await getCurrentAdmin();

  return (
    <div className="mx-auto w-full max-w-3xl space-y-6">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Selamat datang, {admin.full_name}</h1>
        <p className="mt-1 text-sm text-foreground/60">
          Mulai dengan mengisi Knowledge dan Product supaya chatbot bisa menjawab pertanyaan
          Visitor. Lead akan muncul di sini seiring fitur ditambahkan.
        </p>
      </div>
      <Link
        href="/dashboard/knowledge"
        className="block rounded-lg border border-foreground/10 px-4 py-4 transition hover:bg-foreground/5"
      >
        <p className="text-sm font-semibold">Knowledge</p>
        <p className="mt-0.5 text-xs text-foreground/60">
          Unggah FAQ, ongkir, retur, dan panduan ukuran untuk chatbot.
        </p>
      </Link>
      <Link
        href="/dashboard/products"
        className="block rounded-lg border border-foreground/10 px-4 py-4 transition hover:bg-foreground/5"
      >
        <p className="text-sm font-semibold">Product</p>
        <p className="mt-0.5 text-xs text-foreground/60">
          Kelola katalog baju, celana, rok, dan aksesoris beserta Variant dan stoknya.
        </p>
      </Link>
    </div>
  );
}
