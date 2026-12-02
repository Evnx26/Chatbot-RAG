"use client";

import { useActionState } from "react";
import { buttonRowDanger } from "@/components/ui";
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
        className={buttonRowDanger}
      >
        {pending ? "Menghapus…" : "Hapus"}
      </button>
      {state.error && (
        <p role="alert" className="max-w-48 text-right text-xs text-negative">
          {state.error}
        </p>
      )}
    </form>
  );
}
