import { logout } from "@/app/actions";
import { getCurrentAdmin } from "@/lib/auth";

// Reads the session, so the layout renders it inside <Suspense>.
export async function AdminHeader() {
  const { admin, business } = await getCurrentAdmin();

  return (
    <div className="flex items-center gap-4">
      <div className="text-right">
        <p className="text-sm font-semibold">{business.name}</p>
        <p className="text-xs text-foreground/60">
          {admin.full_name} · {admin.email}
        </p>
      </div>
      <form action={logout}>
        <button
          type="submit"
          className="rounded-lg border border-foreground/20 px-3 py-1.5 text-sm transition hover:bg-foreground/5"
        >
          Keluar
        </button>
      </form>
    </div>
  );
}
