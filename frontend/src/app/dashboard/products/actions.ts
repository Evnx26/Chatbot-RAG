"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { backendFetch } from "@/lib/api";
import { requireSessionToken } from "@/lib/auth";
import { describeError } from "@/lib/products";

const SERVER_DOWN = "Server tidak dapat dihubungi. Coba lagi sebentar lagi.";

// Mirrors MAX_IMPORT_BYTES in the backend (the backend stays the source of truth).
const MAX_IMPORT_BYTES = 2 * 1024 * 1024;

export type ProductFormValues = {
  name: string;
  category: string;
  gender: string;
  price: string;
  description: string;
  image_url: string;
  is_active: boolean;
  variants: { color: string; size: string; stock: string }[];
};

// `values` hands the submitted fields back: React 19 resets a form after its action finishes,
// so without them every failed save would empty the form.
export type ProductFormState = { error?: string; values?: ProductFormValues };

function text(formData: FormData, key: string): string {
  return String(formData.get(key) ?? "").trim();
}

function readVariants(formData: FormData): ProductFormValues["variants"] {
  try {
    const parsed = JSON.parse(String(formData.get("variants") ?? "[]"));
    if (!Array.isArray(parsed)) return [];
    return parsed.map((v) => ({
      color: String(v?.color ?? "").trim(),
      size: String(v?.size ?? "").trim(),
      stock: String(v?.stock ?? "").trim(),
    }));
  } catch {
    return [];
  }
}

// `productId` is bound by the form (`saveProduct.bind(null, id)`); null creates a new Product.
export async function saveProduct(
  productId: string | null,
  _prev: ProductFormState,
  formData: FormData,
): Promise<ProductFormState> {
  const values: ProductFormValues = {
    name: text(formData, "name"),
    category: text(formData, "category"),
    gender: text(formData, "gender"),
    price: text(formData, "price"),
    description: text(formData, "description"),
    image_url: text(formData, "image_url"),
    is_active: formData.get("is_active") === "on",
    variants: readVariants(formData),
  };

  if (!values.name) return { error: "Nama Product wajib diisi.", values };
  const price = Number(values.price.replace(/[.\s]/g, ""));
  if (!values.price || !Number.isInteger(price) || price < 0) {
    return { error: "Harga harus berupa angka rupiah utuh, misalnya 149000.", values };
  }
  const variants = [];
  for (const [index, v] of values.variants.entries()) {
    const stock = Number(v.stock);
    if (!v.color || !v.size) return { error: `Variant #${index + 1}: warna dan ukuran wajib diisi.`, values };
    if (!Number.isInteger(stock) || stock < 0) {
      return { error: `Variant #${index + 1}: stok harus berupa bilangan bulat 0 atau lebih.`, values };
    }
    variants.push({ color: v.color, size: v.size, stock });
  }

  const token = await requireSessionToken();
  const json = {
    name: values.name,
    category: values.category,
    gender: values.gender,
    price,
    description: values.description,
    image_url: values.image_url || null,
    is_active: values.is_active,
    variants,
  };
  let res: Response;
  try {
    res = await backendFetch(productId ? `/products/${encodeURIComponent(productId)}` : "/products", {
      method: productId ? "PUT" : "POST",
      json,
      token,
    });
  } catch {
    return { error: SERVER_DOWN, values };
  }
  if (res.status === 401) redirect("/session-expired");
  if (res.status === 404) return { error: "Product tidak ditemukan. Mungkin sudah dihapus.", values };
  if (!res.ok) {
    const detail = (await res.json().catch(() => null))?.detail;
    return { error: describeError(detail, "Gagal menyimpan Product."), values };
  }

  revalidatePath("/dashboard/products");
  redirect("/dashboard/products");
}

export type DeleteState = { error?: string };

export async function deleteProduct(_prev: DeleteState, formData: FormData): Promise<DeleteState> {
  const id = String(formData.get("id") ?? "");
  if (!id) return { error: "Product tidak dikenali." };
  const token = await requireSessionToken();
  let res: Response;
  try {
    res = await backendFetch(`/products/${encodeURIComponent(id)}`, { method: "DELETE", token });
  } catch {
    return { error: SERVER_DOWN };
  }
  if (res.status === 401) redirect("/session-expired");
  // 404: already deleted elsewhere. The list is refreshed either way so it shows the truth.
  revalidatePath("/dashboard/products");
  if (res.status === 404) return { error: "Product sudah tidak ada." };
  if (!res.ok) return { error: "Gagal menghapus Product. Coba lagi." };
  return {};
}

export type ImportState = {
  error?: string;
  success?: string;
  // One entry per problem the backend found; the file is rejected as a whole.
  rowErrors?: { row: number; message: string }[];
};

export async function importProducts(_prev: ImportState, formData: FormData): Promise<ImportState> {
  const file = formData.get("file");
  if (!(file instanceof File) || file.size === 0) return { error: "Pilih file CSV terlebih dahulu." };
  if (file.size > MAX_IMPORT_BYTES) return { error: "File terlalu besar (maksimal 2 MB)." };

  const token = await requireSessionToken();
  const body = new FormData();
  body.append("file", file, file.name);

  let res: Response;
  try {
    res = await backendFetch("/products/import", { method: "POST", form: body, token });
  } catch {
    return { error: SERVER_DOWN };
  }
  if (res.status === 401) redirect("/session-expired");
  if (!res.ok) {
    const detail = (await res.json().catch(() => null))?.detail;
    if (detail && typeof detail === "object" && Array.isArray(detail.errors)) {
      return { error: String(detail.message ?? "File tidak valid."), rowErrors: detail.errors };
    }
    return { error: describeError(detail, "Gagal mengimpor file.") };
  }

  const result: { created: number; updated: number; variants: number } = await res.json();
  revalidatePath("/dashboard/products");
  return {
    success: `${result.created} Product baru, ${result.updated} diperbarui, ${result.variants} Variant tersimpan.`,
  };
}
