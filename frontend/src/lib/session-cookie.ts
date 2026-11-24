// Name of the cookie holding the Admin's JWT. Shared by lib/session.ts and proxy.ts.
// Kept free of "server-only" and next/headers so the proxy can import it too.
export const SESSION_COOKIE_NAME = "session";
