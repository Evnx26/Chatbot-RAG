import { redirect } from "next/navigation";
import { clearSession } from "@/lib/session";

// Called when the backend rejects the token. Deletes the cookie and goes back to
// login, which avoids a /login -> /dashboard -> /login loop.
export async function GET() {
  await clearSession();
  redirect("/login");
}
