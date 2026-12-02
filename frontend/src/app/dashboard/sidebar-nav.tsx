"use client";

import { BookOpen, LayoutGrid, Shirt } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense } from "react";

const ITEMS = [
  { href: "/dashboard", label: "Ringkasan", icon: LayoutGrid, exact: true },
  { href: "/dashboard/knowledge", label: "Knowledge", icon: BookOpen, exact: false },
  { href: "/dashboard/products", label: "Product", icon: Shirt, exact: false },
] as const;

// The pathname is request-time data, so the active state streams in inside <Suspense>;
// until then the same links render without one, so nothing shifts.
export function SidebarNav() {
  return (
    <Suspense fallback={<NavLinks pathname={null} />}>
      <ActiveNavLinks />
    </Suspense>
  );
}

function ActiveNavLinks() {
  return <NavLinks pathname={usePathname()} />;
}

function NavLinks({ pathname }: { pathname: string | null }) {
  return (
    <nav aria-label="Dashboard" className="-mx-1 flex gap-1 overflow-x-auto px-1 [scrollbar-width:none] md:mx-0 md:flex-col md:overflow-visible md:px-0">
      {ITEMS.map(({ href, label, icon: Icon, exact }) => {
        const active = pathname !== null && (exact ? pathname === href : pathname.startsWith(href));
        return (
          <Link
            key={href}
            href={href}
            aria-current={active ? "page" : undefined}
            className={`flex h-9 shrink-0 items-center gap-3 rounded-lg px-3 text-sm transition-colors duration-150 ease-out outline-none focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent ${
              active
                ? "bg-surface font-medium text-fg shadow-[0_0_0_1px_var(--line),0_1px_2px_rgb(0_0_0/0.04)]"
                : "text-fg-2 hover:bg-fg/5 hover:text-fg"
            }`}
          >
            <Icon aria-hidden size={16} strokeWidth={1.5} className={active ? "text-fg" : "text-fg-3"} />
            {label}
          </Link>
        );
      })}
    </nav>
  );
}
