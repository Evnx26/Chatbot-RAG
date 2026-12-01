import Link from "next/link";
import { ProductForm } from "../product-form";

export const metadata = { title: "Tambah Product · Chatbot RAG UMKM" };

export default function NewProductPage() {
  return (
    <div className="mx-auto w-full max-w-3xl space-y-6">
      <div>
        <Link href="/dashboard/products" className="text-sm text-foreground/60 hover:underline">
          ← Semua Product
        </Link>
        <h1 className="mt-2 text-xl font-semibold tracking-tight">Tambah Product</h1>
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
