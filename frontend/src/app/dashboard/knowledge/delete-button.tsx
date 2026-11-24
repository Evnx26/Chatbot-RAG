"use client";

export function DeleteButton({ filename }: { filename: string }) {
  return (
    <button
      type="submit"
      onClick={(event) => {
        if (!confirm(`Hapus "${filename}"? Chatbot tidak akan bisa memakai isinya lagi.`)) {
          event.preventDefault();
        }
      }}
      className="rounded-lg border border-foreground/20 px-2.5 py-1 text-xs transition hover:bg-red-500/10 hover:text-red-600"
    >
      Hapus
    </button>
  );
}
