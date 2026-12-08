"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { LogOut, MessageSquare, Shield } from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import type { User } from "@/lib/types";

interface NavbarProps {
  user: User;
}

function getInitials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) {
    return "U";
  }
  if (parts.length === 1) {
    return parts[0].slice(0, 2).toUpperCase();
  }
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase();
}

export function Navbar({ user }: NavbarProps) {
  const pathname = usePathname();
  const router = useRouter();

  async function handleLogout() {
    await fetch("/api/auth/logout", { method: "POST" });
    router.push("/login");
    router.refresh();
  }

  return (
    <header className="sticky top-0 z-30 border-b border-zinc-200/70 bg-white/95 backdrop-blur-xs">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-4 sm:px-6">
        <div className="flex items-center gap-6">
          <Link href="/" className="transition-opacity hover:opacity-85">
            <BrandLogo size="sm" />
          </Link>

          <nav className="flex items-center gap-1.5">
            <Link
              href="/"
              className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-medium transition-colors sm:text-sm ${
                pathname === "/"
                  ? "border border-blue-200/80 bg-blue-50/70 text-blue-900"
                  : "text-zinc-600 hover:bg-zinc-100/70 hover:text-zinc-900"
              }`}
            >
              <MessageSquare className="h-3.5 w-3.5" />
              <span>Tanya Jawab</span>
            </Link>
            {user.role === "admin" && (
              <Link
                href="/admin"
                className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-medium transition-colors sm:text-sm ${
                  pathname.startsWith("/admin")
                    ? "border border-blue-200/80 bg-blue-50/70 text-blue-900"
                    : "text-zinc-600 hover:bg-zinc-100/70 hover:text-zinc-900"
                }`}
              >
                <Shield className="h-3.5 w-3.5" />
                <span>Panel Admin</span>
              </Link>
            )}
          </nav>
        </div>

        <div className="flex items-center gap-3">
          <div className="hidden items-center gap-2.5 sm:flex">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-blue-200/80 bg-blue-50 font-mono text-xs font-semibold text-blue-800">
              {getInitials(user.name)}
            </div>
            <div className="text-left leading-tight">
              <p className="text-xs font-semibold text-zinc-900">{user.name}</p>
              <p className="text-[11px] text-zinc-500">
                {user.role === "admin" ? "Administrator" : "User Biasa"}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={handleLogout}
            className="inline-flex items-center gap-1.5 rounded-xl border border-zinc-200/80 bg-white px-3 py-1.5 text-xs font-medium text-zinc-700 shadow-2xs transition-colors hover:border-blue-200 hover:bg-blue-50/70 hover:text-blue-950"
          >
            <LogOut className="h-3.5 w-3.5" />
            <span>Keluar</span>
          </button>
        </div>
      </div>
    </header>
  );
}
