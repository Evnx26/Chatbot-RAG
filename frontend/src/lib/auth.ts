import "server-only";
import { redirect } from "next/navigation";
import { cache } from "react";
import { backendFetch } from "./api";
import { getSessionToken } from "./session";

export type CurrentAdmin = {
  admin: { id: string; email: string; full_name: string };
  business: { id: string; name: string; slug: string };
};

/**
 * The currently logged-in Admin, verified against the backend on every call.
 * Must be called from inside <Suspense> (reading cookies = request-time data).
 * Memoised per request, so several components can call it for one /auth/me.
 */
export const getCurrentAdmin = cache(async (): Promise<CurrentAdmin> => {
  const token = await getSessionToken();
  if (!token) redirect("/login");

  const res = await backendFetch("/auth/me", { token });
  // Expired or invalid token: a cookie cannot be deleted during render, so delete
  // it in a route handler and then continue to /login.
  if (res.status === 401) redirect("/session-expired");
  if (!res.ok) throw new Error(`Backend /auth/me gagal: ${res.status}`);
  return res.json();
});

/** The session token for calls to the backend. Sends the visitor to /login if there is none. */
export async function requireSessionToken(): Promise<string> {
  const token = await getSessionToken();
  if (!token) redirect("/login");
  return token;
}
