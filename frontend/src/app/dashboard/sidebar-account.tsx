import { LogOut } from "lucide-react";
import { logout } from "@/app/actions";
import { getCurrentAdmin } from "@/lib/auth";

// Both read the session, so the layout renders them inside <Suspense>.
// getCurrentAdmin is memoised per request, so this is still one /auth/me.

export async function SidebarBusiness() {
  const { business } = await getCurrentAdmin();

  return (
    <div className="min-w-0">
      <p className="truncate text-base leading-5 font-medium text-fg">{business.name}</p>
      <p className="mt-1 text-xs text-fg-3">Chatbot RAG UMKM</p>
    </div>
  );
}

export async function SidebarAccount() {
  const { admin } = await getCurrentAdmin();

  return (
    <div className="flex items-center justify-between gap-2">
      <div className="min-w-0">
        <p className="truncate text-sm text-fg">{admin.full_name}</p>
        <p className="truncate text-xs text-fg-3">{admin.email}</p>
      </div>
      <form action={logout}>
        <button
          type="submit"
          aria-label="Keluar"
          title="Keluar"
          className="flex size-8 items-center justify-center rounded-lg text-fg-3 transition-colors duration-150 ease-out outline-none hover:bg-fg/5 hover:text-fg focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          <LogOut aria-hidden size={16} strokeWidth={1.5} />
        </button>
      </form>
    </div>
  );
}
