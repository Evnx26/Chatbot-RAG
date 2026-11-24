import { NextResponse } from "next/server";
import type { NextRequest } from "next/server";

// Optimistic check: without a session cookie, redirect straight to /login (307) before rendering.
// Whether the token is valid is still decided by the backend in getCurrentAdmin() (lib/auth.ts).
export function proxy(request: NextRequest) {
  if (!request.cookies.has("session")) {
    return NextResponse.redirect(new URL("/login", request.url));
  }
  return NextResponse.next();
}

export const config = {
  matcher: ["/dashboard/:path*"],
};
