import { formatRupiah, type PublicProduct } from "@/lib/products";

// Display colors for the dots next to a Product. Unknown names fall back to a neutral gray.
const COLOR_DOTS: Record<string, string> = {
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

const SIZE_ORDER = ["XS", "S", "M", "L", "XL", "XXL", "ALL SIZE"];

function sizeRank(size: string): number {
  const known = SIZE_ORDER.indexOf(size);
  if (known >= 0) return known;
  const numeric = Number(size);
  return Number.isFinite(numeric) ? -1000 + numeric : 1000; // trouser sizes first, ascending
}

const BADGE: Record<string, string> = {
  tersedia: "bg-green-500/10 text-green-700 dark:text-green-400",
  "tinggal sedikit": "bg-amber-500/15 text-amber-700 dark:text-amber-400",
  habis: "bg-foreground/10 text-foreground/60",
};

export function ProductCard({ product }: { product: PublicProduct }) {
  const sizes = [...product.sizes].sort((a, b) => sizeRank(a) - sizeRank(b) || a.localeCompare(b));
  // A size counts as sold out only when every color of it is.
  const sizeAvailable = (size: string) =>
    product.variants.some((v) => v.size === size && v.availability !== "habis");
  const lead = product.colors[0];

  return (
    <article className="flex flex-col overflow-hidden rounded-xl border border-foreground/10">
      {product.image_url ? (
        // eslint-disable-next-line @next/next/no-img-element -- Admin-supplied URLs on unknown hosts
        <img src={product.image_url} alt={product.name} className="aspect-[4/5] w-full object-cover" loading="lazy" />
      ) : (
        // No image yet: a quiet placeholder tinted with the Product's first color.
        <div
          role="img"
          aria-label={product.name}
          className="flex aspect-[4/5] w-full items-center justify-center bg-foreground/5 text-5xl font-semibold text-foreground/20"
          style={lead && COLOR_DOTS[lead] ? { backgroundColor: `${COLOR_DOTS[lead]}1a` } : undefined}
        >
          {product.name.charAt(0)}
        </div>
      )}
      <div className="flex flex-1 flex-col gap-3 p-4">
        <div className="flex items-start justify-between gap-2">
          <div>
            <h3 className="text-sm font-semibold">{product.name}</h3>
            <p className="text-xs text-foreground/60">
              {product.category} · {product.gender}
            </p>
          </div>
          <span className={`shrink-0 rounded-full px-2 py-0.5 text-xs ${BADGE[product.availability] ?? BADGE.habis}`}>
            {product.availability}
          </span>
        </div>
        <p className="text-base font-semibold">{formatRupiah(product.price)}</p>
        {product.description && <p className="text-xs text-foreground/70">{product.description}</p>}
        <div className="mt-auto space-y-2">
          <ul className="flex flex-wrap gap-1.5" aria-label="Warna">
            {product.colors.map((color) => (
              <li
                key={color}
                title={color}
                className="size-4 rounded-full border border-foreground/20"
                style={{ backgroundColor: COLOR_DOTS[color] ?? "#d4d4d8" }}
              >
                <span className="sr-only">{color}</span>
              </li>
            ))}
          </ul>
          <ul className="flex flex-wrap gap-1.5" aria-label="Ukuran">
            {sizes.map((size) => (
              <li
                key={size}
                className={`rounded border px-1.5 py-0.5 text-xs ${
                  sizeAvailable(size)
                    ? "border-foreground/30"
                    : "border-foreground/10 text-foreground/40 line-through"
                }`}
              >
                {size}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </article>
  );
}
