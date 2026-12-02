"use client";

import { useActionState, useState } from "react";
import { buttonRowDanger, buttonSecondary, Card, FormError, inputClass, labelClass, SubmitButton } from "@/components/ui";
import { CATEGORIES, GENDERS, swatch } from "@/lib/products";
import { saveProduct, type ProductFormState, type ProductFormValues } from "./actions";

type Row = { key: number; color: string; size: string; stock: string };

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
    <form action={formAction} className="space-y-8" key={JSON.stringify(state.values ?? null)}>
      <Card className="grid gap-5 p-6 sm:grid-cols-2">
        <div className="sm:col-span-2">
          <label htmlFor="name" className={labelClass}>
            Nama Product
          </label>
          <input id="name" name="name" defaultValue={values.name} required maxLength={120} className={`mt-2 ${inputClass}`} />
        </div>
        <div>
          <label htmlFor="category" className={labelClass}>
            Kategori
          </label>
          <select id="category" name="category" defaultValue={values.category || CATEGORIES[0]} className={`mt-2 ${inputClass}`}>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="gender" className={labelClass}>
            Gender
          </label>
          <select id="gender" name="gender" defaultValue={values.gender || GENDERS[0]} className={`mt-2 ${inputClass}`}>
            {GENDERS.map((g) => (
              <option key={g} value={g}>
                {g}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="price" className={labelClass}>
            Harga (rupiah)
          </label>
          <input
            id="price"
            name="price"
            inputMode="numeric"
            defaultValue={values.price}
            required
            placeholder="149000"
            className={`mt-2 ${inputClass}`}
          />
        </div>
        <div>
          <label htmlFor="image_url" className={labelClass}>
            Tautan gambar (opsional)
          </label>
          <input
            id="image_url"
            name="image_url"
            defaultValue={values.image_url}
            placeholder="https://…"
            className={`mt-2 ${inputClass}`}
          />
        </div>
        <div className="sm:col-span-2">
          <label htmlFor="description" className={labelClass}>
            Deskripsi
          </label>
          <textarea
            id="description"
            name="description"
            defaultValue={values.description}
            rows={3}
            maxLength={2000}
            className={`mt-2 ${inputClass}`}
          />
        </div>
        <label className="flex items-center gap-3 text-sm text-fg sm:col-span-2">
          <input type="checkbox" name="is_active" defaultChecked={values.is_active} className="size-4 accent-[var(--accent)]" />
          Tampilkan di landing page dan jawaban chatbot
        </label>
      </Card>

      <Card className="p-6">
      <fieldset className="space-y-4">
        <legend className="text-sm font-medium text-fg">Variant</legend>
        <p className="text-xs leading-4 text-fg-3">
          Satu Variant = satu kombinasi warna dan ukuran, dengan stoknya sendiri. Pengunjung hanya
          melihat label (tersedia, tinggal sedikit, habis), bukan angka stok.
        </p>
        {rows.length === 0 && <p className="text-sm text-fg-2">Belum ada Variant.</p>}
        {rows.map((row, index) => (
          <div key={row.key} className="grid grid-cols-[minmax(0,1fr)_minmax(0,1fr)_96px_auto] items-end gap-2">
            <div>
              <label className="mb-1 block text-xs text-fg-3" htmlFor={`color-${row.key}`}>
                Warna
              </label>
              <div className="relative">
                <span
                  aria-hidden
                  className="pointer-events-none absolute top-1/2 left-3 size-3 -translate-y-1/2 rounded-full shadow-[inset_0_0_0_1px_rgb(0_0_0/0.14)]"
                  style={{ backgroundColor: row.color.trim() ? swatch(row.color) : "transparent" }}
                />
                <input
                  id={`color-${row.key}`}
                  value={row.color}
                  onChange={(e) => update(row.key, { color: e.target.value })}
                  placeholder="hitam"
                  className={`pl-8 ${inputClass}`}
                />
              </div>
            </div>
            <div>
              <label className="mb-1 block text-xs text-fg-3" htmlFor={`size-${row.key}`}>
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
              <label className="mb-1 block text-xs text-fg-3" htmlFor={`stock-${row.key}`}>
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
              className={`${buttonRowDanger} h-9`}
            >
              Hapus
            </button>
          </div>
        ))}
        <button
          type="button"
          onClick={() => setRows((current) => [...current, { key: nextKey++, color: "", size: "", stock: "0" }])}
          className={buttonSecondary}
        >
          Tambah Variant
        </button>
        <input type="hidden" name="variants" value={submittedVariants} />
      </fieldset>
      </Card>

      <FormError message={state.error} />
      <SubmitButton pending={pending} fullWidth={false}>
        Simpan
      </SubmitButton>
    </form>
  );
}
