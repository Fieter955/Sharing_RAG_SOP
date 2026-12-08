"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import {
  BookOpen,
  ChevronDown,
  LogOut,
  MessageSquare,
  PanelLeftClose,
  Search,
  Shield,
  SquarePen,
  Trash2,
  X,
} from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import type { ChatSession, DocumentItem, User } from "@/lib/types";

interface ChatSidebarProps {
  user: User;
  sessions: ChatSession[];
  activeSessionId: number | null;
  documents: DocumentItem[];
  isDesktopOpen: boolean;
  isMobileOpen: boolean;
  onToggleDesktop: () => void;
  onCloseMobile: () => void;
  onSelectSession: (sessionId: number) => void;
  onNewSession: () => void;
  onDeleteSession: (
    event: React.MouseEvent<HTMLButtonElement>,
    sessionId: number
  ) => void;
  onLogout: () => void;
}

interface SessionGroup {
  label: string;
  items: ChatSession[];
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

function getFileTypeBadgeClass(fileType: string): string {
  const normalized = fileType.toLowerCase();
  if (normalized === "pdf") {
    return "border-rose-200/80 bg-rose-50 text-rose-700";
  }
  if (normalized === "docx") {
    return "border-blue-200/80 bg-blue-50 text-blue-700";
  }
  return "border-emerald-200/80 bg-emerald-50 text-emerald-700";
}

function groupSessionsByTime(sessions: ChatSession[]): SessionGroup[] {
  const now = new Date();
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate()).getTime();
  const oneDayMs = 24 * 60 * 60 * 1000;

  const groups: Record<string, ChatSession[]> = {
    "Hari Ini": [],
    Kemarin: [],
    "7 Hari Terakhir": [],
    Sebelumnya: [],
  };

  for (const session of sessions) {
    const updatedMs = new Date(session.updated_at).getTime();
    if (Number.isNaN(updatedMs) || updatedMs >= startOfToday) {
      groups["Hari Ini"].push(session);
    } else if (updatedMs >= startOfToday - oneDayMs) {
      groups["Kemarin"].push(session);
    } else if (updatedMs >= startOfToday - 7 * oneDayMs) {
      groups["7 Hari Terakhir"].push(session);
    } else {
      groups["Sebelumnya"].push(session);
    }
  }

  return Object.entries(groups)
    .filter(([, items]) => items.length > 0)
    .map(([label, items]) => ({ label, items }));
}

export function ChatSidebar({
  user,
  sessions,
  activeSessionId,
  documents,
  isDesktopOpen,
  isMobileOpen,
  onToggleDesktop,
  onCloseMobile,
  onSelectSession,
  onNewSession,
  onDeleteSession,
  onLogout,
}: ChatSidebarProps) {
  const [isDocsExpanded, setIsDocsExpanded] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");

  const filteredSessions = useMemo(() => {
    const trimmed = searchQuery.trim().toLowerCase();
    if (!trimmed) {
      return sessions;
    }
    return sessions.filter((session) =>
      session.title.toLowerCase().includes(trimmed)
    );
  }, [sessions, searchQuery]);

  const groupedSessions = useMemo(
    () => groupSessionsByTime(filteredSessions),
    [filteredSessions]
  );

  function renderSidebarContent(isMobile: boolean) {
    return (
      <div
        className={`flex h-full min-h-0 flex-col ${
          isMobile ? "w-full" : "w-76"
        }`}
      >
        <div className="shrink-0 space-y-3 border-b border-zinc-200/70 p-3.5">
          <div className="flex items-center justify-between px-0.5">
            <Link
              href="/"
              onClick={() => {
                if (isMobile) {
                  onCloseMobile();
                }
              }}
              className="rounded-lg transition-opacity hover:opacity-85"
            >
              <BrandLogo size="sm" />
            </Link>

            {isMobile ? (
              <button
                type="button"
                onClick={onCloseMobile}
                aria-label="Tutup menu sidebar"
                className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-zinc-500 transition-colors hover:bg-zinc-200/60 hover:text-zinc-900"
              >
                <X className="h-4 w-4" />
              </button>
            ) : (
              <button
                type="button"
                onClick={onToggleDesktop}
                aria-label="Tutup sidebar"
                title="Tutup sidebar"
                className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-zinc-500 transition-colors hover:bg-zinc-200/60 hover:text-zinc-900"
              >
                <PanelLeftClose className="h-4 w-4" />
              </button>
            )}
          </div>

          <button
            type="button"
            onClick={onNewSession}
            className="flex w-full items-center justify-between gap-2 rounded-xl border border-zinc-200/80 bg-white px-3.5 py-2.5 text-xs font-medium text-zinc-800 shadow-2xs transition-all duration-200 hover:border-blue-200 hover:bg-blue-50/70 hover:text-blue-950"
          >
            <span className="flex items-center gap-2">
              <SquarePen className="h-3.5 w-3.5 text-blue-600" />
              <span>Percakapan Baru</span>
            </span>
            <span className="font-mono text-[10px] text-zinc-400">Baru</span>
          </button>

          <div className="relative">
            <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-zinc-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Cari riwayat percakapan..."
              aria-label="Cari riwayat percakapan"
              className="w-full rounded-xl border border-zinc-200/80 bg-white py-2 pr-8 pl-8 text-base text-zinc-800 outline-none transition-colors placeholder:text-zinc-400 focus:border-blue-300 lg:text-xs"
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => setSearchQuery("")}
                aria-label="Bersihkan pencarian"
                className="absolute top-1/2 right-2 -translate-y-1/2 rounded-md p-0.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>
        </div>

        <div className="scrollbar-subtle min-h-0 flex-1 space-y-4 overflow-y-auto overscroll-contain p-3">
          <div className="space-y-3">
            {sessions.length === 0 ? (
              <div className="rounded-xl border border-zinc-200/60 bg-white/80 p-3.5 text-xs leading-relaxed text-zinc-500">
                Belum ada riwayat percakapan. Ajukan pertanyaan pertama Anda dari beranda.
              </div>
            ) : groupedSessions.length === 0 ? (
              <p className="px-2 py-1 text-xs text-zinc-400">
                Tidak ada percakapan yang cocok dengan &ldquo;{searchQuery}&rdquo;.
              </p>
            ) : (
              groupedSessions.map((group) => (
                <div key={group.label} className="space-y-1">
                  <p className="px-2 text-[11px] font-medium text-zinc-400">
                    {group.label}
                  </p>
                  <div className="space-y-1">
                    {group.items.map((session) => {
                      const isActive = activeSessionId === session.id;
                      return (
                        <div
                          key={session.id}
                          onClick={() => onSelectSession(session.id)}
                          role="button"
                          tabIndex={0}
                          onKeyDown={(e) => {
                            if (e.key === "Enter" || e.key === " ") {
                              e.preventDefault();
                              onSelectSession(session.id);
                            }
                          }}
                          className={`group flex cursor-pointer items-center justify-between gap-2 rounded-xl border px-2.5 py-2 text-left transition-all duration-200 ease-out ${
                            isActive
                              ? "border-blue-200/80 bg-blue-50/70 text-blue-950 shadow-2xs"
                              : "border-transparent bg-transparent text-zinc-700 hover:border-blue-200/70 hover:bg-blue-50/40 hover:text-blue-950"
                          }`}
                        >
                          <div className="flex min-w-0 items-center gap-2">
                            <MessageSquare
                              className={`h-3.5 w-3.5 shrink-0 ${
                                isActive
                                  ? "text-blue-600"
                                  : "text-zinc-400 group-hover:text-blue-600"
                              }`}
                            />
                            <span className="truncate text-xs font-medium sm:text-[13px]">
                              {session.title}
                            </span>
                          </div>
                          <button
                            type="button"
                            onClick={(e) => onDeleteSession(e, session.id)}
                            aria-label={`Hapus sesi ${session.title}`}
                            className="shrink-0 rounded-md p-1 text-zinc-400 opacity-100 transition-all hover:bg-red-50 hover:text-red-600 focus:opacity-100 sm:opacity-0 sm:group-hover:opacity-100"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                          </button>
                        </div>
                      );
                    })}
                  </div>
                </div>
              ))
            )}
          </div>

          {user.role === "admin" && (
            <div className="border-t border-zinc-200/70 pt-3">
              <button
                type="button"
                onClick={() => setIsDocsExpanded((prev) => !prev)}
                aria-expanded={isDocsExpanded}
                className="flex w-full items-center justify-between gap-2 rounded-xl px-2.5 py-2 text-left text-xs font-medium text-zinc-700 transition-colors hover:bg-blue-50/50 hover:text-blue-950"
              >
                <span className="flex items-center gap-2 truncate">
                  <BookOpen className="h-3.5 w-3.5 shrink-0 text-blue-600" />
                  <span className="truncate">
                    Dokumen Pengetahuan
                  </span>
                  <span className="rounded-md border border-zinc-200/80 bg-white px-1.5 py-0.5 font-mono text-[10px] text-zinc-500">
                    {documents.length}
                  </span>
                </span>
                <ChevronDown
                  className={`h-3.5 w-3.5 shrink-0 transition-transform duration-200 ${
                    isDocsExpanded ? "rotate-180" : ""
                  }`}
                />
              </button>

              {isDocsExpanded && (
                <div className="mt-2 space-y-1.5 px-1">
                  {documents.length === 0 ? (
                    <p className="px-1.5 text-xs text-zinc-500">
                      Belum ada dokumen. Unggah di Panel Admin.
                    </p>
                  ) : (
                    documents.map((doc) => (
                      <div
                        key={doc.id}
                        className="flex items-center justify-between gap-2 rounded-xl border border-zinc-200/70 bg-white px-2.5 py-2 text-xs transition-colors hover:border-blue-200/80"
                      >
                        <div className="flex min-w-0 items-center gap-2">
                          <span
                            className={`shrink-0 rounded-md border px-1.5 py-0.5 font-mono text-[10px] font-medium uppercase ${getFileTypeBadgeClass(
                              doc.file_type
                            )}`}
                          >
                            {doc.file_type}
                          </span>
                          <span className="truncate font-medium text-zinc-800">
                            {doc.filename}
                          </span>
                        </div>
                        <span className="shrink-0 font-mono text-[11px] text-zinc-500">
                          {doc.chunk_count}c
                        </span>
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>
          )}
        </div>

        <div className="shrink-0 space-y-2.5 border-t border-zinc-200/70 bg-zinc-50/95 p-3">
          {user.role === "admin" && (
            <Link
              href="/admin"
              onClick={() => {
                if (isMobile) {
                  onCloseMobile();
                }
              }}
              className="flex w-full items-center justify-between gap-2 rounded-xl border border-zinc-200/80 bg-white px-3 py-2 text-xs font-medium text-zinc-700 shadow-2xs transition-all hover:border-blue-200 hover:bg-blue-50/70 hover:text-blue-950"
            >
              <span className="flex items-center gap-2">
                <Shield className="h-3.5 w-3.5 text-blue-600" />
                <span>Panel Admin</span>
              </span>
              <span className="font-mono text-[10px] text-zinc-400">Kelola</span>
            </Link>
          )}

          <div className="flex items-center justify-between gap-2 rounded-xl border border-zinc-200/70 bg-white p-2.5">
            <div className="flex min-w-0 items-center gap-2.5">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-blue-200/80 bg-blue-50 font-mono text-xs font-semibold text-blue-800">
                {getInitials(user.name)}
              </div>
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold text-zinc-900">
                  {user.name}
                </p>
                <p className="truncate text-[11px] text-zinc-500">
                  {user.role === "admin" ? "Administrator" : "User Biasa"}
                </p>
              </div>
            </div>
            <button
              type="button"
              onClick={onLogout}
              aria-label="Keluar"
              title="Keluar"
              className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-zinc-200/80 bg-zinc-50 px-2.5 py-1.5 text-xs font-medium text-zinc-700 transition-colors hover:border-blue-200 hover:bg-blue-50/70 hover:text-blue-900"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span>Keluar</span>
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <>
      <aside
        aria-hidden={!isDesktopOpen}
        className={`hidden h-full shrink-0 flex-col overflow-hidden bg-zinc-50/75 transition-[width] duration-200 ease-out lg:flex ${
          isDesktopOpen ? "w-76 border-r border-zinc-200/70" : "w-0 border-r-0"
        }`}
      >
        {renderSidebarContent(false)}
      </aside>

      <div className="lg:hidden">
        {isMobileOpen && (
          <div
            onClick={onCloseMobile}
            aria-hidden="true"
            className="fixed inset-0 z-40 bg-zinc-900/20 backdrop-blur-[1px] transition-opacity"
          />
        )}

        <aside
          aria-hidden={!isMobileOpen}
          className={`fixed inset-y-0 left-0 z-50 flex w-[84vw] max-w-[310px] flex-col overflow-hidden border-r border-zinc-200/80 bg-zinc-50 shadow-xl transition-transform duration-200 ease-out ${
            isMobileOpen
              ? "translate-x-0"
              : "pointer-events-none -translate-x-full"
          }`}
        >
          {renderSidebarContent(true)}
        </aside>
      </div>
    </>
  );
}
