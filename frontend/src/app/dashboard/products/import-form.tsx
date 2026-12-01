"use client";

import { useActionState } from "react";
import { FormError, FormSuccess, SubmitButton } from "@/components/ui";
import { importProducts, type ImportState } from "./actions";

const initialState: ImportState = {};

export function ImportForm() {
  const [state, formAction, pending] = useActionState(importProducts, initialState);

  return (
    <form action={formAction} className="space-y-3 rounded-lg border border-foreground/10 p-4">
      <div>
        <label htmlFor="file" className="block text-sm font-medium">
          Impor dari CSV
        </label>
        <p className="mt-0.5 text-xs text-foreground/60">
          Satu baris per Variant (warna dan ukuran). Product dengan nama yang sama diperbarui dan
          seluruh Variant-nya diganti; Product lain tidak disentuh. Kalau ada baris yang salah,
          tidak ada yang diimpor dan semua masalahnya ditampilkan. Maksimal 2 MB.{" "}
          <a href="/dashboard/products/template" className="underline" download>
            Unduh templat
          </a>
        </p>
        <input
          id="file"
          name="file"
          type="file"
          accept=".csv,text/csv"
          required
          className="mt-2 block w-full text-sm file:mr-3 file:rounded-lg file:border-0 file:bg-foreground/10 file:px-3 file:py-2 file:text-sm file:font-medium"
        />
      </div>
      <FormError message={state.error} />
      {state.rowErrors && state.rowErrors.length > 0 && (
        <ul className="max-h-56 list-disc space-y-1 overflow-auto rounded-lg bg-red-500/10 py-2 pr-3 pl-7 text-sm text-red-600 dark:text-red-400">
          {state.rowErrors.map((e, index) => (
            <li key={index}>
              {e.row > 0 ? `Baris ${e.row}: ` : ""}
              {e.message}
            </li>
          ))}
        </ul>
      )}
      <FormSuccess message={state.success} />
      <div className="max-w-40">
        <SubmitButton pending={pending}>Impor</SubmitButton>
      </div>
    </form>
  );
}
