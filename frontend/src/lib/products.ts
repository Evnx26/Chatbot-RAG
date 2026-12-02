// Shapes and vocabulary shared by the Product pages. Mirrors app/catalog/schemas.py and
// app/catalog/constants.py in the backend; the backend stays the source of truth.

export const CATEGORIES = ["baju", "celana", "rok", "aksesoris"] as const;
export const GENDERS = ["pria", "wanita", "unisex"] as const;

export type Category = (typeof CATEGORIES)[number];
export type Gender = (typeof GENDERS)[number];

export type Variant = { id?: string; color: string; size: string; stock: number };

export type Product = {
  id: string;
  name: string;
  slug: string;
  category: Category;
  gender: Gender;
  price: number;
  description: string;
  image_url: string | null;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  variants: Variant[];
};

export type PublicVariant = { color: string; size: string; availability: string };

export type PublicProduct = {
  name: string;
  slug: string;
  category: Category;
  gender: Gender;
  price: number;
  description: string;
  image_url: string | null;
  colors: string[];
  sizes: string[];
  availability: string;
  variants: PublicVariant[];
};

// Display colors for the dots next to a Product. Unknown names fall back to a neutral gray.
export const COLOR_DOTS: Record<string, string> = {
  hitam: "#171717",
  putih: "#ffffff",
  merah: "#dc2626",
  "merah muda": "#f9a8d4",
  biru: "#2563eb",
  "biru muda": "#93c5fd",
  "biru tua": "#1e40af",
  navy: "#1e3a8a",
  hijau: "#16a34a",
  krem: "#f3e5c8",
  "abu-abu": "#9ca3af",
  cokelat: "#78350f",
  khaki: "#c3b091",
  kuning: "#facc15",
  ungu: "#7c3aed",
};

/** Swatch color for a Variant color name; unknown names fall back to a neutral gray. */
export function swatch(color: string): string {
  return COLOR_DOTS[color.trim().toLowerCase()] ?? "#d4d4d8";
}

export function formatRupiah(amount: number): string {
  return "Rp" + amount.toLocaleString("id-ID");
}

export function totalStock(variants: Variant[]): number {
  return variants.reduce((sum, v) => sum + v.stock, 0);
}

const FIELD_LABELS: Record<string, string> = {
  name: "Nama",
  category: "Kategori",
  gender: "Gender",
  price: "Harga",
  description: "Deskripsi",
  image_url: "Gambar",
  variants: "Variant",
  color: "Warna",
  size: "Ukuran",
  stock: "Stok",
};

/** Turn a FastAPI error body (a message, or a list of validation errors) into one readable line. */
export function describeError(detail: unknown, fallback: string): string {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length > 0) {
    return detail
      .map((item: { loc?: (string | number)[]; msg?: string }) => {
        const path = (item.loc ?? []).filter((part) => part !== "body");
        const label = path
          .map((part) => (typeof part === "number" ? `#${part + 1}` : (FIELD_LABELS[part] ?? part)))
          .join(" ");
        // Pydantic prefixes custom messages with "Value error, ".
        const message = (item.msg ?? "tidak valid").replace(/^Value error, /, "");
        return label ? `${label}: ${message}` : message;
      })
      .join("; ");
  }
  return fallback;
}
