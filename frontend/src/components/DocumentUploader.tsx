"use client";

import { useState } from "react";
import { CheckCircle2, FileText, Loader2, Upload, X } from "lucide-react";
import type { DocumentItem, DocumentUploadResponse } from "@/lib/types";

interface DocumentUploaderProps {
  onUploaded: (doc: DocumentItem) => void;
}

const ALLOWED_EXTENSIONS = [".pdf", ".docx", ".txt"];
const MAX_SIZE_BYTES = 15 * 1024 * 1024;

function getExtensionBadgeStyle(filename: string): {
  ext: string;
  classes: string;
} {
  const lower = filename.toLowerCase();
  if (lower.endsWith(".pdf")) {
    return { ext: "PDF", classes: "border-rose-200/80 bg-rose-50 text-rose-700" };
  }
  if (lower.endsWith(".docx")) {
    return { ext: "DOCX", classes: "border-blue-200/80 bg-blue-50 text-blue-700" };
  }
  return {
    ext: "TXT",
    classes: "border-emerald-200/80 bg-emerald-50 text-emerald-700",
  };
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`;
  }
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`;
  }
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function DocumentUploader({ onUploaded }: DocumentUploaderProps) {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isDragging, setIsDragging] = useState(false);
  const [isUploading, setIsUploading] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  function validateAndSetFile(file: File | null) {
    setErrorMessage(null);
    setStatusMessage(null);
    if (!file) {
      setSelectedFile(null);
      return;
    }

    const lowerName = file.name.toLowerCase();
    const isAllowed = ALLOWED_EXTENSIONS.some((ext) => lowerName.endsWith(ext));
    if (!isAllowed) {
      setErrorMessage("Format berkas harus berupa .pdf, .docx, atau .txt.");
      return;
    }

    if (file.size > MAX_SIZE_BYTES) {
      setErrorMessage("Ukuran berkas melebihi batas maksimum 15 MB.");
      return;
    }

    setSelectedFile(file);
  }

  function handleDragOver(event: React.DragEvent<HTMLLabelElement>) {
    event.preventDefault();
    event.stopPropagation();
    if (!isDragging) {
      setIsDragging(true);
    }
  }

  function handleDragLeave(event: React.DragEvent<HTMLLabelElement>) {
    event.preventDefault();
    event.stopPropagation();
    setIsDragging(false);
  }

  function handleDrop(event: React.DragEvent<HTMLLabelElement>) {
    event.preventDefault();
    event.stopPropagation();
    setIsDragging(false);
    const droppedFile = event.dataTransfer.files?.[0] || null;
    validateAndSetFile(droppedFile);
  }

  async function handleUpload(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!selectedFile || isUploading) {
      return;
    }

    setIsUploading(true);
    setErrorMessage(null);
    setStatusMessage(null);

    try {
      const formData = new FormData();
      formData.append("file", selectedFile);

      const res = await fetch("/api/documents/upload", {
        method: "POST",
        body: formData,
      });

      const data = await res.json();
      if (!res.ok) {
        setErrorMessage(data.detail || "Gagal mengunggah dokumen.");
        return;
      }

      const result = data as DocumentUploadResponse;
      setStatusMessage(result.message);
      setSelectedFile(null);
      onUploaded(result.document);
    } catch {
      setErrorMessage("Terjadi kesalahan jaringan saat mengunggah dokumen.");
    } finally {
      setIsUploading(false);
    }
  }

  const badgeInfo = selectedFile
    ? getExtensionBadgeStyle(selectedFile.name)
    : null;

  return (
    <div className="rounded-2xl border border-zinc-200/70 bg-zinc-50/70 p-6 sm:p-7">
      <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-center">
        <div>
          <h2 className="text-xl font-bold tracking-tight text-zinc-900">
            Unggah Dokumen Pengetahuan
          </h2>
          <p className="mt-1 text-sm text-zinc-500">
            Seret atau pilih berkas PDF, DOCX, atau TXT (maksimal 15 MB) untuk
            dipotong otomatis per sub judul dan diindeks ke Qdrant.
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-1.5 font-mono text-[11px]">
          <span className="rounded-md border border-rose-200/80 bg-rose-50 px-2 py-0.5 text-rose-700">
            .PDF
          </span>
          <span className="rounded-md border border-blue-200/80 bg-blue-50 px-2 py-0.5 text-blue-700">
            .DOCX
          </span>
          <span className="rounded-md border border-emerald-200/80 bg-emerald-50 px-2 py-0.5 text-emerald-700">
            .TXT
          </span>
        </div>
      </div>

      <form onSubmit={handleUpload} className="mt-5 space-y-4">
        <label
          htmlFor="document-file"
          onDragOver={handleDragOver}
          onDragEnter={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
          className={`group flex cursor-pointer flex-col items-center justify-center rounded-2xl border border-dashed px-6 py-9 text-center transition-all duration-300 ease-out ${
            isDragging
              ? "border-blue-400 bg-blue-50/60"
              : "border-zinc-300 bg-white hover:border-blue-300 hover:bg-blue-50/30"
          }`}
        >
          <span className="flex h-11 w-11 items-center justify-center rounded-2xl border border-zinc-200/80 bg-zinc-50 text-zinc-500 transition-colors duration-300 group-hover:border-blue-200 group-hover:bg-blue-50 group-hover:text-blue-600">
            <Upload className="h-5 w-5" />
          </span>
          <span className="mt-3 text-sm font-semibold text-zinc-800">
            {isDragging
              ? "Lepaskan berkas di sini untuk mengunggah"
              : "Seret berkas ke sini atau klik untuk memilih"}
          </span>
          <span className="mt-1 text-xs text-zinc-500">
            Maksimum ukuran berkas{" "}
            <span className="font-mono text-zinc-700">15 MB</span> · Ekstraksi
            berbasis hierarki sub judul
          </span>
          <input
            id="document-file"
            type="file"
            accept=".pdf,.docx,.txt"
            className="hidden"
            onChange={(e) => validateAndSetFile(e.target.files?.[0] || null)}
          />
        </label>

        {selectedFile && badgeInfo && (
          <div className="flex items-center justify-between gap-3 rounded-xl border border-blue-200/80 bg-white px-4 py-3 shadow-2xs">
            <div className="flex min-w-0 items-center gap-3">
              <span
                className={`shrink-0 rounded-lg border px-2 py-1 font-mono text-[11px] font-semibold ${badgeInfo.classes}`}
              >
                {badgeInfo.ext}
              </span>
              <div className="min-w-0">
                <p className="truncate text-sm font-medium text-zinc-900">
                  {selectedFile.name}
                </p>
                <p className="font-mono text-xs text-zinc-500">
                  {formatFileSize(selectedFile.size)} · Siap diproses
                </p>
              </div>
            </div>
            <button
              type="button"
              disabled={isUploading}
              onClick={() => setSelectedFile(null)}
              aria-label="Batalkan berkas terpilih"
              className="rounded-lg p-1.5 text-zinc-400 transition-colors hover:bg-zinc-100 hover:text-zinc-700 disabled:opacity-40"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        )}

        {errorMessage && (
          <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-2.5 text-sm text-red-700">
            {errorMessage}
          </div>
        )}

        {statusMessage && (
          <div className="flex items-start gap-2.5 rounded-xl border border-blue-200 bg-blue-50/70 px-4 py-3 text-sm text-blue-950">
            <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-blue-600" />
            <span>{statusMessage}</span>
          </div>
        )}

        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
          <div className="flex items-center gap-2 text-xs text-zinc-500">
            {isUploading ? (
              <>
                <Loader2 className="h-3.5 w-3.5 animate-spin text-blue-600" />
                <span>
                  Mengekstrak teks, memotong per sub judul, dan mengindeks vektor
                  ke Qdrant...
                </span>
              </>
            ) : (
              <>
                <FileText className="h-3.5 w-3.5 text-zinc-400" />
                <span>Proses berjalan non-blocking di worker pool backend.</span>
              </>
            )}
          </div>

          <button
            type="submit"
            disabled={!selectedFile || isUploading}
            className="inline-flex shrink-0 items-center justify-center gap-2 rounded-xl bg-zinc-900 px-5 py-2.5 text-sm font-medium text-white shadow-2xs transition-colors hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isUploading && <Loader2 className="h-4 w-4 animate-spin" />}
            <span>
              {isUploading
                ? "Memotong & Mengindeks..."
                : "Proses & Simpan ke Qdrant"}
            </span>
          </button>
        </div>
      </form>
    </div>
  );
}
