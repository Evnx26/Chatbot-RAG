"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { backendFetch } from "@/lib/api";
import { requireSessionToken } from "@/lib/auth";

export type UploadState = { error?: string; success?: string };

// Mirrors MAX_UPLOAD_BYTES in the backend (the backend stays the source of truth).
const MAX_UPLOAD_BYTES = 5 * 1024 * 1024;

export async function uploadKnowledge(_prev: UploadState, formData: FormData): Promise<UploadState> {
  const file = formData.get("file");
  if (!(file instanceof File) || file.size === 0) return { error: "Pilih file terlebih dahulu." };
  if (file.size > MAX_UPLOAD_BYTES) return { error: "File terlalu besar (maksimal 5 MB)." };

  const token = await requireSessionToken();
  const body = new FormData();
  body.append("file", file, file.name);

  let res: Response;
  try {
    res = await backendFetch("/knowledge", { method: "POST", form: body, token });
  } catch {
    return { error: "Server tidak dapat dihubungi. Coba lagi sebentar lagi." };
  }
  if (res.status === 401) redirect("/session-expired");
  if (!res.ok) {
    const detail = (await res.json().catch(() => null))?.detail;
    // FastAPI validation errors carry a list instead of a message.
    return { error: typeof detail === "string" ? detail : "Gagal mengunggah file." };
  }

  const knowledge = await res.json();
  revalidatePath("/dashboard/knowledge");
  return { success: `${knowledge.filename} berhasil diproses (${knowledge.chunk_count} bagian).` };
}

export async function deleteKnowledge(formData: FormData) {
  const id = String(formData.get("id") ?? "");
  if (!id) return;
  const token = await requireSessionToken();
  const res = await backendFetch(`/knowledge/${encodeURIComponent(id)}`, { method: "DELETE", token });
  if (res.status === 401) redirect("/session-expired");
  revalidatePath("/dashboard/knowledge");
}
