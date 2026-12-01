import { backendFetch } from "@/lib/api";
import { requireSessionToken } from "@/lib/auth";

// The CSV template lives in the backend (it is the format the importer actually accepts).
// The browser never talks to the backend, so this route fetches it with the session token.
export async function GET() {
  const token = await requireSessionToken();
  const res = await backendFetch("/products/import-template", { token });
  if (!res.ok) return new Response("Templat tidak tersedia.", { status: 502 });
  return new Response(await res.arrayBuffer(), {  // raw bytes: keeps the BOM Excel needs for UTF-8
    headers: {
      "Content-Type": "text/csv; charset=utf-8",
      "Content-Disposition": 'attachment; filename="template-produk.csv"',
    },
  });
}
