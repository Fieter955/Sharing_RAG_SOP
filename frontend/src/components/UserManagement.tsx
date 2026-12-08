"use client";

import { useMemo, useState } from "react";
import { Search, X } from "lucide-react";
import type { User, UserRole } from "@/lib/types";

interface UserManagementProps {
  users: User[];
  currentAdminId: number;
  onRoleUpdated: (updated: User) => void;
}

type RoleFilter = "all" | "admin" | "user";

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

function formatDate(isoDate?: string): string {
  if (!isoDate) {
    return "";
  }
  try {
    return new Intl.DateTimeFormat("id-ID", {
      day: "numeric",
      month: "short",
      year: "numeric",
    }).format(new Date(isoDate));
  } catch {
    return "";
  }
}

export function UserManagement({
  users,
  currentAdminId,
  onRoleUpdated,
}: UserManagementProps) {
  const [updatingId, setUpdatingId] = useState<number | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [roleFilter, setRoleFilter] = useState<RoleFilter>("all");

  const filteredUsers = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return users.filter((item) => {
      const matchesRole = roleFilter === "all" || item.role === roleFilter;
      if (!matchesRole) {
        return false;
      }
      if (!q) {
        return true;
      }
      return (
        item.name.toLowerCase().includes(q) ||
        item.email.toLowerCase().includes(q)
      );
    });
  }, [users, searchQuery, roleFilter]);

  async function handleRoleChange(userId: number, role: UserRole) {
    setErrorMessage(null);
    setUpdatingId(userId);
    try {
      const res = await fetch(`/api/users/${userId}/role`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ role }),
      });
      const data = await res.json();
      if (!res.ok) {
        setErrorMessage(data.detail || "Gagal mengubah peran pengguna.");
        return;
      }
      onRoleUpdated(data as User);
    } catch {
      setErrorMessage("Terjadi kesalahan jaringan saat memperbarui peran.");
    } finally {
      setUpdatingId(null);
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-zinc-900">
            Manajemen Akun Pengguna
          </h2>
          <p className="mt-1 text-sm text-zinc-500">
            Atur peran akses antara Administrator dan User Biasa.
          </p>
        </div>

        <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
          <div className="relative">
            <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-zinc-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Cari nama atau email..."
              aria-label="Cari pengguna"
              className="w-full rounded-xl border border-zinc-200/80 bg-white py-2 pr-8 pl-8 text-xs text-zinc-800 outline-none transition-colors placeholder:text-zinc-400 focus:border-blue-300 sm:w-56"
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => setSearchQuery("")}
                aria-label="Hapus pencarian pengguna"
                className="absolute top-1/2 right-2 -translate-y-1/2 rounded-md p-0.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          <div className="inline-flex rounded-xl border border-zinc-200/80 bg-zinc-50/80 p-1">
            {(
              [
                { id: "all", label: "Semua" },
                { id: "admin", label: "Admin" },
                { id: "user", label: "User" },
              ] as { id: RoleFilter; label: string }[]
            ).map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => setRoleFilter(item.id)}
                className={`rounded-lg px-2.5 py-1 text-[11px] font-medium transition-colors ${
                  roleFilter === item.id
                    ? "bg-white text-zinc-900 shadow-2xs"
                    : "text-zinc-500 hover:text-zinc-900"
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {errorMessage && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
          {errorMessage}
        </div>
      )}

      {filteredUsers.length === 0 ? (
        <div className="rounded-2xl border border-zinc-200/70 bg-zinc-50/70 p-6 text-sm text-zinc-500">
          Tidak ada pengguna yang sesuai dengan filter pencarian.
        </div>
      ) : (
        <div className="space-y-3">
          {filteredUsers.map((item) => {
            const isSelf = item.id === currentAdminId;
            const joinedAt = formatDate(item.created_at);

            return (
              <div
                key={item.id}
                className="group flex flex-col justify-between gap-3 rounded-2xl border border-zinc-200/70 bg-zinc-50/70 p-5 transition-all duration-300 ease-out hover:border-blue-300/80 hover:bg-blue-50/30 hover:shadow-xs sm:flex-row sm:items-center"
              >
                <div className="flex min-w-0 items-center gap-3.5">
                  <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-zinc-200/80 bg-white font-mono text-xs font-semibold text-zinc-700 transition-colors duration-300 group-hover:border-blue-200/80 group-hover:bg-blue-50/90 group-hover:text-blue-900">
                    {getInitials(item.name)}
                  </div>
                  <div className="min-w-0 space-y-0.5">
                    <p className="truncate text-sm font-semibold text-zinc-900">
                      <span className="-mx-2.5 inline-block rounded-lg bg-transparent px-2.5 py-0.5 transition-all duration-300 ease-out group-hover:bg-blue-100/70 group-hover:text-blue-950">
                        {item.name}
                      </span>
                      {isSelf && (
                        <span className="ml-1 font-mono text-[11px] font-normal text-blue-600">
                          (Anda)
                        </span>
                      )}
                    </p>
                    <p className="truncate text-xs text-zinc-500">
                      {item.email}
                      {joinedAt && (
                        <span className="text-zinc-400">
                          {" "}
                          · Bergabung {joinedAt}
                        </span>
                      )}
                    </p>
                  </div>
                </div>

                <div className="flex shrink-0 items-center gap-2.5">
                  {updatingId === item.id && (
                    <span className="text-xs text-blue-600">Memperbarui...</span>
                  )}
                  <select
                    aria-label={`Peran untuk ${item.email}`}
                    value={item.role}
                    disabled={isSelf || updatingId === item.id}
                    onChange={(e) =>
                      handleRoleChange(item.id, e.target.value as UserRole)
                    }
                    className="rounded-xl border border-zinc-200/80 bg-white px-3 py-1.5 text-xs font-medium text-zinc-700 outline-none transition-colors focus:border-blue-400 disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    <option value="user">User Biasa</option>
                    <option value="admin">Administrator</option>
                  </select>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
