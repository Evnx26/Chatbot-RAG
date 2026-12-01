import Link from "next/link";
import { Suspense } from "react";
import { AdminHeader } from "./admin-header";

export default function DashboardLayout({ children }: LayoutProps<"/dashboard">) {
  return (
    <div className="flex flex-1 flex-col">
      <header className="flex items-center justify-between gap-4 border-b border-foreground/10 px-6 py-4">
        <nav className="flex gap-5 text-sm font-medium">
          <Link href="/dashboard" className="hover:underline">
            Ringkasan
          </Link>
          <Link href="/dashboard/knowledge" className="hover:underline">
            Knowledge
          </Link>
          <Link href="/dashboard/products" className="hover:underline">
            Product
          </Link>
        </nav>
        {/* The session read stays out of the layout's top level (see Next.js auth guide). */}
        <Suspense fallback={<div className="h-9" />}>
          <AdminHeader />
        </Suspense>
      </header>
      <main className="flex-1 px-6 py-8">{children}</main>
    </div>
  );
}
