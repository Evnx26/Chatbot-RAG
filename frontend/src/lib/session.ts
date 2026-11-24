import "server-only";
import { cookies } from "next/headers";
import { SESSION_COOKIE_NAME } from "./session-cookie";

const FALLBACK_MAX_AGE_SECONDS = 60 * 60;

// The cookie lifetime follows the JWT `exp`. This only sets the cookie's age:
// whether the token is valid is still decided by the backend.
function secondsUntilExpiry(token: string): number {
  try {
    const payload = JSON.parse(
      Buffer.from(token.split(".")[1], "base64url").toString("utf8"),
    );
    const remaining = Math.floor(payload.exp - Date.now() / 1000);
    return remaining > 0 ? remaining : FALLBACK_MAX_AGE_SECONDS;
  } catch {
    return FALLBACK_MAX_AGE_SECONDS;
  }
}

export async function setSession(token: string) {
  (await cookies()).set(SESSION_COOKIE_NAME, token, {
    httpOnly: true,
    sameSite: "lax",
    // Local HTTP only in this project. Add `secure: true` if HTTPS is ever used.
    path: "/",
    maxAge: secondsUntilExpiry(token),
  });
}

export async function getSessionToken(): Promise<string | undefined> {
  return (await cookies()).get(SESSION_COOKIE_NAME)?.value;
}

export async function clearSession() {
  (await cookies()).delete(SESSION_COOKIE_NAME);
}
