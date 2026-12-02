import { FileText } from "lucide-react";
import { redirect } from "next/navigation";
import { Suspense } from "react";
import { Card, EmptyState, PageHeader, ReadDot } from "@/components/ui";
import { backendFetch } from "@/lib/api";
import { requireSessionToken } from "@/lib/auth";
import { formatCount, formatDate, formatSize, type Knowledge } from "@/lib/knowledge";
import { deleteKnowledge } from "./actions";
import { DeleteButton } from "./delete-button";
import { UploadForm } from "./upload-form";

export const metadata = { title: "Knowledge · Chatbot RAG UMKM" };

export default function KnowledgePage() {
  return (
    <div className="space-y-8">
      <PageHeader
        title="Knowledge"
        description="Informasi yang dipakai chatbot untuk menjawab Visitor. Chatbot hanya menjawab dari isi file di sini."
      />
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_320px]">
        {/* First in reading order on small screens, the side column on wide ones. */}
        <Card className="p-5 lg:sticky lg:top-10 lg:order-last">
          <UploadForm />
        </Card>
        {/* Reading the session is request-time data, so the list sits inside <Suspense>. */}
        <Suspense fallback={<p className="text-sm text-fg-2">Memuat daftar…</p>}>
          <KnowledgeList />
        </Suspense>
      </div>
    </div>
  );
}

async function KnowledgeList() {
  const token = await requireSessionToken();
  const res = await backendFetch("/knowledge", { token });
  if (res.status === 401) redirect("/session-expired");
  if (!res.ok) throw new Error(`Backend /knowledge gagal: ${res.status}`);
  const items: Knowledge[] = await res.json();

  if (items.length === 0) {
    return <EmptyState>Belum ada Knowledge. Unggah file pertama Anda.</EmptyState>;
  }

  const chunks = items.reduce((sum, k) => sum + k.chunk_count, 0);

  return (
    <Card className="rise-in overflow-hidden">
      <div className="flex items-center justify-between gap-4 border-b border-line px-5 py-3">
        <ReadDot read label="Dibaca chatbot" />
        <span className="font-mono text-xs text-fg-3 tabular-nums">
          {formatCount(items.length)} file · {formatCount(chunks)} bagian
        </span>
      </div>
      <ul className="divide-y divide-line">
        {items.map((item) => (
          <li key={item.id} className="flex items-center gap-4 px-5 py-3">
            <span className="flex size-9 shrink-0 items-center justify-center rounded-lg bg-raised text-fg-3">
              <FileText aria-hidden size={16} strokeWidth={1.5} />
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm text-fg">{item.filename}</p>
              <p className="mt-1 font-mono text-xs text-fg-3 tabular-nums">
                {formatCount(item.chunk_count)} bagian · {formatSize(item.byte_size)} · {formatDate(item.created_at)}
              </p>
            </div>
            <form action={deleteKnowledge}>
              <input type="hidden" name="id" value={item.id} />
              <DeleteButton filename={item.filename} />
            </form>
          </li>
        ))}
      </ul>
    </Card>
  );
}
