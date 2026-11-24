import "server-only";
import { redirect } from "next/navigation";
import { backendFetch } from "./api";
import { getSessionToken } from "./session";

export type CurrentAdmin = {
  admin: { id: string; email: string; full_name: string };
  business: { id: string; name: string; slug: string };
};

/**
 * The currently logged-in Admin, verified against the backend on every call.
 * Must be called from inside <Suspense> (reading cookies = request-time data).
 */
export async function getCurrentAdmin(): Promise<CurrentAdmin> {
  const token = await getSessionToken();
  if (!token) redirect("/login");

  const res = await backendFetch("/auth/me", { token });
  // Expired or invalid token: a cookie cannot be deleted during render, so delete
  // it in a route handler and then continue to /login.
  if (res.status === 401) redirect("/session-expired");
  if (!res.ok) throw new Error(`Backend /auth/me gagal: ${res.status}`);
  return res.json();
}
