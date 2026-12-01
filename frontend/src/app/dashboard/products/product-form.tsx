"use client";

import { useActionState, useState } from "react";
import { FormError, SubmitButton } from "@/components/ui";
import { CATEGORIES, GENDERS } from "@/lib/products";
import { saveProduct, type ProductFormState, type ProductFormValues } from "./actions";

type Row = { key: number; color: string; size: string; stock: string };

const inputClass =
  "block w-full rounded-lg border border-foreground/20 bg-background px-3 py-2 text-sm outline-none transition focus:border-foreground focus:ring-2 focus:ring-foreground/10";

let nextKey = 1;
function toRows(variants: ProductFormValues["variants"]): Row[] {
  return variants.map((v) => ({ key: nextKey++, ...v }));
}

export function ProductForm({
  productId,
  initial,
}: {
  productId: string | null;
  initial: ProductFormValues;
}) {
  const [state, formAction, pending] = useActionState(saveProduct.bind(null, productId), {} as ProductFormState);
  // After a failed save the server hands the submitted values back, so nothing typed is lost.
  const values = state.values ?? initial;
  const [rows, setRows] = useState<Row[]>(() => toRows(values.variants));
  const [seenValues, setSeenValues] = useState(state.values);
  if (state.values !== seenValues) {
    setSeenValues(state.values);
    if (state.values) setRows(toRows(state.values.variants));
  }

  function update(key: number, patch: Partial<Row>) {
    setRows((current) => current.map((row) => (row.key === key ? { ...row, ...patch } : row)));
  }

  const submittedVariants = JSON.stringify(rows.map(({ color, size, stock }) => ({ color, size, stock })));

  return (
    // `key` remounts the uncontrolled inputs whenever the server hands submitted values back.
    <form action={formAction} className="space-y-6" key={JSON.stringify(state.values ?? null)}>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <label htmlFor="name" className="block text-sm font-medium">
            Nama Product
          </label>
          <input id="name" name="name" defaultValue={values.name} required maxLength={120} className={`mt-1.5 ${inputClass}`} />
        </div>
        <div>
          <label htmlFor="category" className="block text-sm font-medium">
            Kategori
          </label>
          <select id="category" name="category" defaultValue={values.category || CATEGORIES[0]} className={`mt-1.5 ${inputClass}`}>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="gender" className="block text-sm font-medium">
            Gender
          </label>
          <select id="gender" name="gender" defaultValue={values.gender || GENDERS[0]} className={`mt-1.5 ${inputClass}`}>
            {GENDERS.map((g) => (
              <option key={g} value={g}>
                {g}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="price" className="block text-sm font-medium">
            Harga (rupiah)
          </label>
          <input
            id="price"
            name="price"
            inputMode="numeric"
            defaultValue={values.price}
            required
            placeholder="149000"
            className={`mt-1.5 ${inputClass}`}
          />
        </div>
        <div>
          <label htmlFor="image_url" className="block text-sm font-medium">
            Tautan gambar (opsional)
          </label>
          <input
            id="image_url"
            name="image_url"
            defaultValue={values.image_url}
            placeholder="https://…"
            className={`mt-1.5 ${inputClass}`}
          />
        </div>
        <div className="sm:col-span-2">
          <label htmlFor="description" className="block text-sm font-medium">
            Deskripsi
          </label>
          <textarea
            id="description"
            name="description"
            defaultValue={values.description}
            rows={3}
            maxLength={2000}
            className={`mt-1.5 ${inputClass}`}
          />
        </div>
        <label className="flex items-center gap-2 text-sm sm:col-span-2">
          <input type="checkbox" name="is_active" defaultChecked={values.is_active} className="size-4" />
          Tampilkan di landing page dan jawaban chatbot
        </label>
      </div>

      <fieldset className="space-y-3">
        <legend className="text-sm font-medium">Variant</legend>
        <p className="text-xs text-foreground/60">
          Satu Variant = satu kombinasi warna dan ukuran, dengan stoknya sendiri. Pengunjung hanya
          melihat label (tersedia, tinggal sedikit, habis), bukan angka stok.
        </p>
        {rows.length === 0 && <p className="text-sm text-foreground/60">Belum ada Variant.</p>}
        {rows.map((row, index) => (
          <div key={row.key} className="grid grid-cols-[1fr_1fr_6rem_auto] items-end gap-2">
            <div>
              <label className="block text-xs text-foreground/60" htmlFor={`color-${row.key}`}>
                Warna
              </label>
              <input
                id={`color-${row.key}`}
                value={row.color}
                onChange={(e) => update(row.key, { color: e.target.value })}
                placeholder="hitam"
                className={inputClass}
              />
            </div>
            <div>
              <label className="block text-xs text-foreground/60" htmlFor={`size-${row.key}`}>
                Ukuran
              </label>
              <input
                id={`size-${row.key}`}
                value={row.size}
                onChange={(e) => update(row.key, { size: e.target.value })}
                placeholder="M"
                className={inputClass}
              />
            </div>
            <div>
              <label className="block text-xs text-foreground/60" htmlFor={`stock-${row.key}`}>
                Stok
              </label>
              <input
                id={`stock-${row.key}`}
                value={row.stock}
                inputMode="numeric"
                onChange={(e) => update(row.key, { stock: e.target.value })}
                placeholder="0"
                className={inputClass}
              />
            </div>
            <button
              type="button"
              aria-label={`Hapus Variant #${index + 1}`}
              onClick={() => setRows((current) => current.filter((r) => r.key !== row.key))}
              className="rounded-lg border border-foreground/20 px-2.5 py-2 text-xs transition hover:bg-red-500/10 hover:text-red-600"
            >
              Hapus
            </button>
          </div>
        ))}
        <button
          type="button"
          onClick={() => setRows((current) => [...current, { key: nextKey++, color: "", size: "", stock: "0" }])}
          className="rounded-lg border border-foreground/20 px-3 py-1.5 text-sm transition hover:bg-foreground/5"
        >
          Tambah Variant
        </button>
        <input type="hidden" name="variants" value={submittedVariants} />
      </fieldset>

      <FormError message={state.error} />
      <div className="max-w-40">
        <SubmitButton pending={pending}>Simpan</SubmitButton>
      </div>
    </form>
  );
}
