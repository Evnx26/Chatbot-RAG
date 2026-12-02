import { ArrowLeft } from "lucide-react";
import Link from "next/link";
import { ProductForm } from "../product-form";

export const metadata = { title: "Tambah Product · Chatbot RAG UMKM" };

export default function NewProductPage() {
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
        <h1 className="mt-4 text-2xl leading-tight font-medium text-fg">Tambah Product</h1>
      </div>
      <ProductForm
        productId={null}
        initial={{
          name: "",
          category: "",
          gender: "",
          price: "",
          description: "",
          image_url: "",
          is_active: true,
          variants: [{ color: "", size: "", stock: "0" }],
        }}
      />
    </div>
  );
}
