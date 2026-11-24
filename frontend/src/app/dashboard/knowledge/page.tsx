import { redirect } from "next/navigation";
import { Suspense } from "react";
import { backendFetch } from "@/lib/api";
import { requireSessionToken } from "@/lib/auth";
import { deleteKnowledge } from "./actions";
import { DeleteButton } from "./delete-button";
import { UploadForm } from "./upload-form";

export const metadata = { title: "Knowledge · Chatbot RAG UMKM" };

type Knowledge = {
  id: string;
  filename: string;
  byte_size: number;
  chunk_count: number;
  created_at: string;
};

export default function KnowledgePage() {
  return (
    <div className="mx-auto w-full max-w-3xl space-y-8">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">Knowledge</h1>
        <p className="mt-1 text-sm text-foreground/60">
          Informasi yang dipakai chatbot untuk menjawab Visitor. Chatbot hanya menjawab dari isi
          file di sini.
        </p>
      </div>
      <UploadForm />
      {/* Reading the session is request-time data, so the list sits inside <Suspense>. */}
      <Suspense fallback={<p className="text-sm text-foreground/60">Memuat daftar…</p>}>
        <KnowledgeList />
      </Suspense>
    </div>
  );
}

function formatSize(bytes: number): string {
  return bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / 1024 / 1024).toFixed(1)} MB`;
}

async function KnowledgeList() {
  const token = await requireSessionToken();
  const res = await backendFetch("/knowledge", { token });
  if (res.status === 401) redirect("/session-expired");
  if (!res.ok) throw new Error(`Backend /knowledge gagal: ${res.status}`);
  const items: Knowledge[] = await res.json();

  if (items.length === 0) {
    return (
      <p className="rounded-lg border border-dashed border-foreground/20 px-4 py-8 text-center text-sm text-foreground/60">
        Belum ada Knowledge. Unggah file pertama Anda di atas.
      </p>
    );
  }

  return (
    <ul className="divide-y divide-foreground/10 rounded-lg border border-foreground/10">
      {items.map((item) => (
        <li key={item.id} className="flex items-center justify-between gap-4 px-4 py-3">
          <div className="min-w-0">
            <p className="truncate text-sm font-medium">{item.filename}</p>
            <p className="text-xs text-foreground/60">
              {item.chunk_count} bagian · {formatSize(item.byte_size)} ·{" "}
              {new Date(item.created_at).toLocaleDateString("id-ID", { dateStyle: "medium" })}
            </p>
          </div>
          <form action={deleteKnowledge}>
            <input type="hidden" name="id" value={item.id} />
            <DeleteButton filename={item.filename} />
          </form>
        </li>
      ))}
    </ul>
  );
}
