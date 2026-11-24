import "server-only";

// Server-only (Server Actions / Server Components). In Phase 0 the browser never
// calls the backend directly, so the token never touches client JS.
const BACKEND_URL = process.env.BACKEND_URL ?? "http://localhost:8000";

type BackendInit = {
  method?: "GET" | "POST";
  json?: unknown;
  token?: string;
};

export async function backendFetch(path: string, init: BackendInit = {}) {
  const headers: Record<string, string> = {};
  if (init.json !== undefined) headers["Content-Type"] = "application/json";
  if (init.token) headers["Authorization"] = `Bearer ${init.token}`;
  return fetch(`${BACKEND_URL}${path}`, {
    method: init.method ?? "GET",
    headers,
    body: init.json !== undefined ? JSON.stringify(init.json) : undefined,
    cache: "no-store",
  });
}
