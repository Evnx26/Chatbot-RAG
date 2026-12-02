import { Suspense } from "react";
import { SidebarAccount, SidebarBusiness } from "./sidebar-account";
import { SidebarNav } from "./sidebar-nav";

export default function DashboardLayout({ children }: LayoutProps<"/dashboard">) {
  return (
    <div className="flex flex-1 flex-col bg-canvas text-fg md:flex-row">
      <aside className="flex shrink-0 flex-col gap-6 border-b border-line bg-sidebar px-4 py-4 md:sticky md:top-0 md:h-dvh md:w-60 md:border-r md:border-b-0 md:py-6">
        {/* The session read stays out of the layout's top level (see Next.js auth guide). */}
        <div className="px-3">
          <Suspense fallback={<div className="h-10" />}>
            <SidebarBusiness />
          </Suspense>
        </div>
        <SidebarNav />
        <div className="border-t border-line pt-4 pl-3 md:mt-auto">
          <Suspense fallback={<div className="h-9" />}>
            <SidebarAccount />
          </Suspense>
        </div>
      </aside>
      <main className="min-w-0 flex-1 px-6 py-8 md:px-10 md:py-10">
        <div className="mx-auto w-full max-w-6xl">{children}</div>
      </main>
    </div>
  );
}
