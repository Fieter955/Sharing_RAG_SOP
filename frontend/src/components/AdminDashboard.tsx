"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { BookOpen, FileText, Layers, Users } from "lucide-react";
import { DocumentList } from "@/components/DocumentList";
import { DocumentUploader } from "@/components/DocumentUploader";
import { UserManagement } from "@/components/UserManagement";
import type { DocumentItem, User } from "@/lib/types";

interface AdminDashboardProps {
  currentUser: User;
}

type AdminTab = "documents" | "users";

function formatTotalSize(totalBytes: number): string {
  if (totalBytes < 1024) {
    return `${totalBytes} B`;
  }
  if (totalBytes < 1024 * 1024) {
    return `${(totalBytes / 1024).toFixed(1)} KB`;
  }
  return `${(totalBytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function AdminDashboard({ currentUser }: AdminDashboardProps) {
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [users, setUsers] = useState<User[]>([]);
  const [activeTab, setActiveTab] = useState<AdminTab>("documents");
  const [isLoading, setIsLoading] = useState(true);

  const loadAdminData = useCallback(async () => {
    setIsLoading(true);
    try {
      const [docsRes, usersRes] = await Promise.all([
        fetch("/api/documents", { cache: "no-store" }),
        fetch("/api/users", { cache: "no-store" }),
      ]);
      if (docsRes.ok) {
        setDocuments(await docsRes.json());
      }
      if (usersRes.ok) {
        setUsers(await usersRes.json());
      }
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAdminData();
  }, [loadAdminData]);

  const stats = useMemo(() => {
    const totalChunks = documents.reduce((acc, doc) => acc + doc.chunk_count, 0);
    const totalBytes = documents.reduce((acc, doc) => acc + doc.file_size, 0);
    const totalHeadings = documents.reduce(
      (acc, doc) => acc + doc.headings.length,
      0
    );
    const pdfCount = documents.filter((d) => d.file_type === "pdf").length;
    const docxCount = documents.filter((d) => d.file_type === "docx").length;
    const txtCount = documents.filter((d) => d.file_type === "txt").length;
    const adminCount = users.filter((u) => u.role === "admin").length;
    const standardCount = users.length - adminCount;

    return {
      totalChunks,
      totalBytes,
      totalHeadings,
      pdfCount,
      docxCount,
      txtCount,
      adminCount,
      standardCount,
    };
  }, [documents, users]);

  const kpiCards = [
    {
      title: "Dokumen Terindeks",
      value: documents.length,
      detail: `${stats.pdfCount} PDF · ${stats.docxCount} DOCX · ${stats.txtCount} TXT`,
      badge: formatTotalSize(stats.totalBytes),
      icon: FileText,
    },
    {
      title: "Total Chunk Vektor",
      value: stats.totalChunks,
      detail: "Tersimpan di Qdrant",
      badge: "Top-3 Retrieval",
      icon: Layers,
    },
    {
      title: "Sub Judul Terstruktur",
      value: stats.totalHeadings,
      detail: "Navigasi hierarki dokumen",
      badge: "Markdown Split",
      icon: BookOpen,
    },
    {
      title: "Pengguna Terdaftar",
      value: users.length,
      detail: `${stats.adminCount} Admin · ${stats.standardCount} User Biasa`,
      badge: "RBAC Aktif",
      icon: Users,
    },
  ];

  return (
    <main className="surface-aura min-h-[calc(100vh-4rem)]">
      <div className="mx-auto max-w-6xl space-y-8 px-4 py-8 sm:px-6 sm:py-10">
        <div className="flex flex-col justify-between gap-4 border-b border-zinc-200/70 pb-6 sm:flex-row sm:items-end">
          <div>
            <h1 className="font-display text-3xl font-medium tracking-tight text-zinc-900 sm:text-4xl">
              Panel Administrator
            </h1>
            <p className="mt-1.5 text-sm text-zinc-600">
              Kelola dokumen pengetahuan berbasis sub judul, vektor Qdrant, dan hak
              akses pengguna SharingRAG.
            </p>
          </div>

          <div className="inline-flex shrink-0 rounded-xl border border-zinc-200/80 bg-zinc-50/80 p-1">
            <button
              type="button"
              onClick={() => setActiveTab("documents")}
              className={`rounded-lg px-3.5 py-1.5 text-xs font-medium transition-colors sm:text-sm ${
                activeTab === "documents"
                  ? "bg-white text-zinc-900 shadow-2xs"
                  : "text-zinc-600 hover:text-zinc-900"
              }`}
            >
              Basis Dokumen{" "}
              <span className="ml-1 font-mono text-[11px] text-blue-600">
                {documents.length}
              </span>
            </button>
            <button
              type="button"
              onClick={() => setActiveTab("users")}
              className={`rounded-lg px-3.5 py-1.5 text-xs font-medium transition-colors sm:text-sm ${
                activeTab === "users"
                  ? "bg-white text-zinc-900 shadow-2xs"
                  : "text-zinc-600 hover:text-zinc-900"
              }`}
            >
              Manajemen Pengguna{" "}
              <span className="ml-1 font-mono text-[11px] text-blue-600">
                {users.length}
              </span>
            </button>
          </div>
        </div>

        <section className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {kpiCards.map((card) => {
            const Icon = card.icon;
            return (
              <div
                key={card.title}
                className="group rounded-2xl border border-zinc-200/70 bg-zinc-50/70 p-5 transition-all duration-300 ease-out hover:border-blue-300/80 hover:bg-blue-50/30 hover:shadow-xs"
              >
                <div className="flex items-start justify-between gap-2">
                  <h2 className="text-xs font-semibold text-zinc-700">
                    <span className="-mx-2 inline-block rounded-lg bg-transparent px-2 py-0.5 transition-all duration-300 ease-out group-hover:bg-blue-100/70 group-hover:text-blue-950">
                      {card.title}
                    </span>
                  </h2>
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl border border-zinc-200/80 bg-white text-zinc-500 transition-colors duration-300 group-hover:border-blue-200/80 group-hover:bg-blue-50/90 group-hover:text-blue-700">
                    <Icon className="h-4 w-4" />
                  </span>
                </div>

                <p className="mt-3 font-mono text-2xl font-semibold tracking-tight text-zinc-900">
                  {isLoading ? "—" : card.value}
                </p>

                <div className="mt-3 flex items-center justify-between gap-2 border-t border-zinc-200/60 pt-2.5 text-[11px]">
                  <span className="truncate text-zinc-500">{card.detail}</span>
                  <span className="shrink-0 rounded-md border border-zinc-200/80 bg-white px-2 py-0.5 font-mono text-[10px] text-zinc-600 transition-colors duration-300 group-hover:border-blue-200/80 group-hover:bg-blue-50/90 group-hover:text-blue-900">
                    {card.badge}
                  </span>
                </div>
              </div>
            );
          })}
        </section>

        {activeTab === "documents" ? (
          <div className="space-y-8">
            <DocumentUploader
              onUploaded={(newDoc) => setDocuments((prev) => [newDoc, ...prev])}
            />

            {isLoading ? (
              <div className="space-y-3">
                <div className="h-28 rounded-2xl border border-zinc-200/70 bg-zinc-50/70" />
                <div className="h-28 rounded-2xl border border-zinc-200/70 bg-zinc-50/70" />
              </div>
            ) : (
              <DocumentList
                documents={documents}
                onDeleted={(deletedId) =>
                  setDocuments((prev) =>
                    prev.filter((item) => item.id !== deletedId)
                  )
                }
              />
            )}
          </div>
        ) : isLoading ? (
          <div className="space-y-3">
            <div className="h-20 rounded-2xl border border-zinc-200/70 bg-zinc-50/70" />
            <div className="h-20 rounded-2xl border border-zinc-200/70 bg-zinc-50/70" />
          </div>
        ) : (
          <UserManagement
            users={users}
            currentAdminId={currentUser.id}
            onRoleUpdated={(updated) =>
              setUsers((prev) =>
                prev.map((item) => (item.id === updated.id ? updated : item))
              )
            }
          />
        )}
      </div>
    </main>
  );
}
