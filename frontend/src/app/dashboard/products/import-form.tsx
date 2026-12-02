"use client";

import { Download } from "lucide-react";
import { useActionState } from "react";
import { Card, fileInputClass, FormError, FormSuccess, labelClass, linkClass, SubmitButton } from "@/components/ui";
import { importProducts, type ImportState } from "./actions";

const initialState: ImportState = {};

export function ImportForm() {
  const [state, formAction, pending] = useActionState(importProducts, initialState);

  return (
    <Card className="p-5">
      <form action={formAction} className="space-y-4">
        <div className="space-y-4">
          <div>
            <label htmlFor="file" className={labelClass}>
              Impor dari CSV
            </label>
            <p className="mt-1 max-w-2xl text-xs leading-4 text-fg-3">
              Satu baris per Variant (warna dan ukuran). Product dengan nama yang sama diperbarui dan
              seluruh Variant-nya diganti; Product lain tidak disentuh. Kalau ada baris yang salah,
              tidak ada yang diimpor dan semua masalahnya ditampilkan. Maksimal 2 MB.
            </p>
            <a
              href="/dashboard/products/template"
              download
              className={`mt-2 inline-flex items-center gap-2 text-xs ${linkClass}`}
            >
              <Download aria-hidden size={14} strokeWidth={1.5} />
              Unduh templat
            </a>
          </div>
          <div className="flex flex-wrap items-center gap-3">
            <input
              id="file"
              name="file"
              type="file"
              accept=".csv,text/csv"
              required
              className={`w-auto max-w-80 ${fileInputClass}`}
            />
            <SubmitButton pending={pending} fullWidth={false}>
              Impor
            </SubmitButton>
          </div>
        </div>
        <FormError message={state.error} />
        {state.rowErrors && state.rowErrors.length > 0 && (
          <ul className="max-h-56 list-disc space-y-1 overflow-auto rounded-lg bg-negative-soft py-2 pr-3 pl-8 text-sm text-negative">
            {state.rowErrors.map((e, index) => (
              <li key={index}>
                {e.row > 0 ? `Baris ${e.row}: ` : ""}
                {e.message}
              </li>
            ))}
          </ul>
        )}
        <FormSuccess message={state.success} />
      </form>
    </Card>
  );
}
