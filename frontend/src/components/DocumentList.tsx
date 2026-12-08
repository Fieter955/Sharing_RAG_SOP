"use client";

import { useMemo, useState } from "react";
import { ChevronDown, Search, Trash2, X } from "lucide-react";
import type { DocumentItem } from "@/lib/types";

interface DocumentListProps {
  documents: DocumentItem[];
  onDeleted: (documentId: number) => void;
}

type FileFilter = "all" | "pdf" | "docx" | "txt";

function formatFileSize(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`;
  }
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatUploadDate(isoDate: string): string {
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

function getFileBadgeClasses(fileType: string): string {
  const lower = fileType.toLowerCase();
  if (lower === "pdf") {
    return "border-rose-200/80 bg-rose-50 text-rose-700";
  }
  if (lower === "docx") {
    return "border-blue-200/80 bg-blue-50 text-blue-700";
  }
  return "border-emerald-200/80 bg-emerald-50 text-emerald-700";
}

export function DocumentList({ documents, onDeleted }: DocumentListProps) {
  const [searchQuery, setSearchQuery] = useState("");
  const [fileFilter, setFileFilter] = useState<FileFilter>("all");
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);
  const [deletingId, setDeletingId] = useState<number | null>(null);
  const [expandedDocIds, setExpandedDocIds] = useState<Record<number, boolean>>(
    {}
  );

  const filteredDocuments = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return documents.filter((doc) => {
      const matchesType =
        fileFilter === "all" || doc.file_type.toLowerCase() === fileFilter;
      if (!matchesType) {
        return false;
      }
      if (!q) {
        return true;
      }
      const inFilename = doc.filename.toLowerCase().includes(q);
      const inHeadings = doc.headings.some((h) => h.toLowerCase().includes(q));
      return inFilename || inHeadings;
    });
  }, [documents, searchQuery, fileFilter]);

  async function handleConfirmDelete(documentId: number) {
    setDeletingId(documentId);
    try {
      const res = await fetch(`/api/documents/${documentId}`, {
        method: "DELETE",
      });
      if (res.ok) {
        setConfirmDeleteId(null);
        onDeleted(documentId);
      }
    } finally {
      setDeletingId(null);
    }
  }

  function toggleExpandedHeadings(docId: number) {
    setExpandedDocIds((prev) => ({ ...prev, [docId]: !prev[docId] }));
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-zinc-900">
            Daftar Dokumen Terindeks
          </h2>
          <p className="mt-1 text-sm text-zinc-500">
            Menampilkan berkas aktif dan sub judul yang diekstrak ke vektor
            database.
          </p>
        </div>

        <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
          <div className="relative">
            <Search className="pointer-events-none absolute top-1/2 left-3 h-3.5 w-3.5 -translate-y-1/2 text-zinc-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Cari nama file atau sub judul..."
              aria-label="Cari dokumen"
              className="w-full rounded-xl border border-zinc-200/80 bg-white py-2 pr-8 pl-8 text-xs text-zinc-800 outline-none transition-colors placeholder:text-zinc-400 focus:border-blue-300 sm:w-64"
            />
            {searchQuery && (
              <button
                type="button"
                onClick={() => setSearchQuery("")}
                aria-label="Hapus kata kunci pencarian"
                className="absolute top-1/2 right-2 -translate-y-1/2 rounded-md p-0.5 text-zinc-400 hover:bg-zinc-100 hover:text-zinc-700"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          <div className="inline-flex rounded-xl border border-zinc-200/80 bg-zinc-50/80 p-1">
            {(["all", "pdf", "docx", "txt"] as FileFilter[]).map((type) => (
              <button
                key={type}
                type="button"
                onClick={() => setFileFilter(type)}
                className={`rounded-lg px-2.5 py-1 font-mono text-[11px] font-medium uppercase transition-colors ${
                  fileFilter === type
                    ? "bg-white text-zinc-900 shadow-2xs"
                    : "text-zinc-500 hover:text-zinc-900"
                }`}
              >
                {type === "all" ? "Semua" : type}
              </button>
            ))}
          </div>
        </div>
      </div>

      {documents.length === 0 ? (
        <div className="rounded-2xl border border-zinc-200/70 bg-zinc-50/70 p-6 text-sm text-zinc-500">
          Belum ada dokumen yang diindeks.
        </div>
      ) : filteredDocuments.length === 0 ? (
        <div className="rounded-2xl border border-zinc-200/70 bg-zinc-50/70 p-6 text-sm text-zinc-500">
          Tidak ada dokumen yang cocok dengan filter pencarian saat ini.
        </div>
      ) : (
        <div className="space-y-4">
          {filteredDocuments.map((doc) => {
            const isExpanded = Boolean(expandedDocIds[doc.id]);
            const hasMoreHeadings = doc.headings.length > 6;
            const visibleHeadings = isExpanded
              ? doc.headings
              : doc.headings.slice(0, 6);
            const isConfirmingDelete = confirmDeleteId === doc.id;

            return (
              <div
                key={doc.id}
                className="group space-y-4 rounded-2xl border border-zinc-200/70 bg-zinc-50/70 p-6 transition-all duration-300 ease-out hover:border-blue-300/80 hover:bg-blue-50/30 hover:shadow-xs sm:p-7"
              >
                <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                  <div className="min-w-0 space-y-1">
                    <div className="flex items-center gap-2.5">
                      <span
                        className={`shrink-0 rounded-lg border px-2 py-0.5 font-mono text-[11px] font-semibold uppercase ${getFileBadgeClasses(
                          doc.file_type
                        )}`}
                      >
                        {doc.file_type}
                      </span>
                      <h3 className="truncate text-lg font-semibold leading-snug text-zinc-900">
                        <span className="-mx-2.5 inline-block rounded-lg bg-transparent px-2.5 py-0.5 transition-all duration-300 ease-out group-hover:bg-blue-100/70 group-hover:text-blue-950">
                          {doc.filename}
                        </span>
                      </h3>
                    </div>
                    <p className="text-sm font-medium text-blue-600">
                      <span className="font-mono">{doc.chunk_count} chunk</span>{" "}
                      <span className="font-normal text-zinc-400">
                        · {formatFileSize(doc.file_size)} ·{" "}
                        {doc.headings.length} sub judul
                        {doc.created_at
                          ? ` · Diunggah ${formatUploadDate(doc.created_at)}`
                          : ""}
                      </span>
                    </p>
                  </div>

                  {isConfirmingDelete ? (
                    <div className="flex shrink-0 items-center gap-2">
                      <button
                        type="button"
                        disabled={deletingId === doc.id}
                        onClick={() => handleConfirmDelete(doc.id)}
                        className="rounded-lg border border-red-200 bg-red-600 px-3 py-1.5 text-xs font-medium text-white transition-colors hover:bg-red-700 disabled:opacity-60"
                      >
                        {deletingId === doc.id
                          ? "Menghapus..."
                          : "Konfirmasi Hapus"}
                      </button>
                      <button
                        type="button"
                        disabled={deletingId === doc.id}
                        onClick={() => setConfirmDeleteId(null)}
                        className="rounded-lg border border-zinc-200/80 bg-white px-3 py-1.5 text-xs font-medium text-zinc-700 transition-colors hover:bg-zinc-100"
                      >
                        Batal
                      </button>
                    </div>
                  ) : (
                    <button
                      type="button"
                      onClick={() => setConfirmDeleteId(doc.id)}
                      className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-zinc-200/80 bg-white px-3 py-1.5 text-xs font-medium text-zinc-700 transition-colors hover:border-red-200 hover:bg-red-50 hover:text-red-700"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      <span>Hapus</span>
                    </button>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-2 pt-1">
                  {visibleHeadings.map((heading) => (
                    <span
                      key={heading}
                      className="rounded-lg border border-zinc-200/80 bg-white px-2.5 py-1 text-xs font-medium text-zinc-700 transition-colors duration-300 group-hover:border-blue-200/80 group-hover:bg-blue-50/90 group-hover:text-blue-900"
                    >
                      {heading}
                    </span>
                  ))}

                  {hasMoreHeadings && (
                    <button
                      type="button"
                      onClick={() => toggleExpandedHeadings(doc.id)}
                      className="inline-flex items-center gap-1 rounded-lg border border-zinc-200/80 bg-white px-2.5 py-1 text-xs font-medium text-blue-700 transition-colors hover:border-blue-200 hover:bg-blue-50"
                    >
                      <span>
                        {isExpanded
                          ? "Tampilkan lebih sedikit"
                          : `+${doc.headings.length - 6} sub judul lainnya`}
                      </span>
                      <ChevronDown
                        className={`h-3 w-3 transition-transform duration-200 ${
                          isExpanded ? "rotate-180" : ""
                        }`}
                      />
                    </button>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
