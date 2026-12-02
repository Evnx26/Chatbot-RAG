// Shape of a Knowledge file as the backend lists it (GET /knowledge).

export type Knowledge = {
  id: string;
  filename: string;
  byte_size: number;
  chunk_count: number;
  created_at: string;
};

export function formatSize(bytes: number): string {
  return bytes < 1024 * 1024
    ? `${Math.max(1, Math.round(bytes / 1024))} KB`
    : `${(bytes / 1024 / 1024).toLocaleString("id-ID", { maximumFractionDigits: 1 })} MB`;
}

export function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString("id-ID", { day: "numeric", month: "short", year: "numeric" });
}

export function formatCount(n: number): string {
  return n.toLocaleString("id-ID");
}
