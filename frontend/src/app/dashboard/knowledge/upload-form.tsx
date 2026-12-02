"use client";

import { useActionState } from "react";
import { fileInputClass, FormError, FormSuccess, labelClass, SubmitButton } from "@/components/ui";
import { uploadKnowledge, type UploadState } from "./actions";

const initialState: UploadState = {};

export function UploadForm() {
  const [state, formAction, pending] = useActionState(uploadKnowledge, initialState);

  return (
    <form action={formAction} className="space-y-4">
      <div>
        <label htmlFor="file" className={labelClass}>
          Tambah Knowledge
        </label>
        <p className="mt-1 text-xs leading-4 text-fg-3">
          PDF, DOCX, TXT, atau MD berisi FAQ, ongkir, retur, panduan ukuran, dan sejenisnya.
          Maksimal 5 MB. PDF hasil scan (berupa gambar) belum didukung.
        </p>
        <input id="file" name="file" type="file" accept=".pdf,.docx,.txt,.md" required className={`mt-4 ${fileInputClass}`} />
      </div>
      <FormError message={state.error} />
      <FormSuccess message={state.success} />
      <SubmitButton pending={pending} fullWidth={false}>
        Unggah
      </SubmitButton>
      {pending && (
        <p className="text-xs text-fg-3">Sedang membaca dan mengindeks file, ini bisa memakan beberapa detik…</p>
      )}
    </form>
  );
}
