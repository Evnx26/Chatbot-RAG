"use client";

import { buttonRowDanger } from "@/components/ui";

export function DeleteButton({ filename }: { filename: string }) {
  return (
    <button
      type="submit"
      onClick={(event) => {
        if (!confirm(`Hapus "${filename}"? Chatbot tidak akan bisa memakai isinya lagi.`)) {
          event.preventDefault();
        }
      }}
      className={buttonRowDanger}
    >
      Hapus
    </button>
  );
}
