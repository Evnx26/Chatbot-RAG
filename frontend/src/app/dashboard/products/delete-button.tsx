"use client";

import { useActionState } from "react";
import { deleteProduct, type DeleteState } from "./actions";

const initialState: DeleteState = {};

// Owns its form so a failed delete (already gone, backend down) can say so instead of
// silently doing nothing.
export function DeleteProduct({ id, name }: { id: string; name: string }) {
  const [state, formAction, pending] = useActionState(deleteProduct, initialState);

  return (
    <form action={formAction} className="flex flex-col items-end gap-1">
      <input type="hidden" name="id" value={id} />
      <button
        type="submit"
        disabled={pending}
        onClick={(event) => {
          if (!confirm(`Hapus "${name}" beserta semua Variant-nya? Tindakan ini tidak bisa dibatalkan.`)) {
            event.preventDefault();
          }
        }}
        className="rounded-lg border border-foreground/20 px-2.5 py-1 text-xs transition hover:bg-red-500/10 hover:text-red-600 disabled:opacity-50"
      >
        {pending ? "Menghapus…" : "Hapus"}
      </button>
      {state.error && (
        <p role="alert" className="max-w-48 text-right text-xs text-red-600 dark:text-red-400">
          {state.error}
        </p>
      )}
    </form>
  );
}
