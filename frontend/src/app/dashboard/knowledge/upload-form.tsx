"use client";

import { useActionState } from "react";
import { FormError, FormSuccess, SubmitButton } from "@/components/ui";
import { uploadKnowledge, type UploadState } from "./actions";

const initialState: UploadState = {};

export function UploadForm() {
  const [state, formAction, pending] = useActionState(uploadKnowledge, initialState);

  return (
    <form action={formAction} className="space-y-3">
      <div>
        <label htmlFor="file" className="block text-sm font-medium">
          Tambah Knowledge
        </label>
        <p className="mt-0.5 text-xs text-foreground/60">
          PDF, DOCX, TXT, atau MD berisi FAQ, ongkir, retur, panduan ukuran, dan sejenisnya.
          Maksimal 5 MB. PDF hasil scan (berupa gambar) belum didukung.
        </p>
        <input
          id="file"
          name="file"
          type="file"
          accept=".pdf,.docx,.txt,.md"
          required
          className="mt-2 block w-full text-sm file:mr-3 file:rounded-lg file:border-0 file:bg-foreground/10 file:px-3 file:py-2 file:text-sm file:font-medium"
        />
      </div>
      <FormError message={state.error} />
      <FormSuccess message={state.success} />
      <div className="max-w-40">
        <SubmitButton pending={pending}>Unggah</SubmitButton>
      </div>
      {pending && (
        <p className="text-xs text-foreground/60">
          Sedang membaca dan mengindeks file, ini bisa memakan beberapa detik…
        </p>
      )}
    </form>
  );
}
