"use client";

import { useState } from "react";
import { Check, ChevronDown, Copy, FileText } from "lucide-react";
import { MarkdownRenderer } from "@/components/MarkdownRenderer";
import type { SourceChunk } from "@/lib/types";

interface SourceChunkDropdownProps {
  sources: SourceChunk[];
}

export function SourceChunkDropdown({ sources }: SourceChunkDropdownProps) {
  const [isOpen, setIsOpen] = useState(false);
  const [activeChunkIndex, setActiveChunkIndex] = useState<number | null>(null);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  async function handleCopyChunk(key: string, text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedKey(key);
      setTimeout(() => setCopiedKey(null), 1800);
    } catch {
      setCopiedKey(null);
    }
  }

  if (!sources || sources.length === 0) {
    return (
      <div className="mt-3.5 border-t border-zinc-200/70 pt-3">
        <button
          type="button"
          onClick={() => setIsOpen((prev) => !prev)}
          aria-expanded={isOpen}
          className="inline-flex items-center gap-2 rounded-xl border border-zinc-200/80 bg-white px-3 py-1.5 text-xs font-medium text-zinc-600 transition-colors hover:border-blue-200 hover:bg-blue-50/70 hover:text-blue-900"
        >
          <FileText className="h-3.5 w-3.5 text-zinc-500" />
          <span>Referensi Jawaban (0 chunk)</span>
          <ChevronDown
            className={`h-3.5 w-3.5 transition-transform duration-200 ${
              isOpen ? "rotate-180" : ""
            }`}
          />
        </button>
        {isOpen && (
          <div className="mt-2.5 rounded-xl border border-zinc-200/70 bg-zinc-50/70 p-3.5 text-xs text-zinc-500">
            Tidak ada potongan dokumen yang cocok ditemukan pada vektor database.
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="mt-4 space-y-2.5 border-t border-zinc-200/70 pt-3.5">
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
        {sources.map((chunk, index) => {
          const isHighlighted = isOpen && activeChunkIndex === index;
          const percent = Math.max(0, Math.min(100, chunk.score * 100)).toFixed(1);
          return (
            <button
              key={`mini-${chunk.document_id}-${chunk.chunk_index}-${index}`}
              type="button"
              onClick={() => {
                setIsOpen(true);
                setActiveChunkIndex(index);
              }}
              className={`group flex flex-col justify-between gap-1.5 rounded-xl border p-2.5 text-left transition-all duration-300 ease-out ${
                isHighlighted
                  ? "border-blue-300 bg-blue-50/50"
                  : "border-zinc-200/70 bg-zinc-50/70 hover:border-blue-300/80 hover:bg-blue-50/30"
              }`}
            >
              <div className="flex w-full items-center justify-between gap-2">
                <span className="rounded-md border border-zinc-200/80 bg-white px-1.5 py-0.5 font-mono text-[10px] font-medium text-blue-700">
                  [{index + 1}]
                </span>
                <span className="font-mono text-[11px] font-medium text-zinc-500 group-hover:text-blue-800">
                  {percent}%
                </span>
              </div>
              <p className="line-clamp-1 text-xs font-semibold text-zinc-900">
                <span className="-mx-1.5 inline-block rounded-md bg-transparent px-1.5 py-0.5 transition-all duration-300 ease-out group-hover:bg-blue-100/70 group-hover:text-blue-950">
                  {chunk.heading_hierarchy || chunk.heading}
                </span>
              </p>
              <p className="truncate text-[11px] text-zinc-500">{chunk.filename}</p>
            </button>
          );
        })}
      </div>

      <div>
        <button
          type="button"
          onClick={() => setIsOpen((prev) => !prev)}
          aria-expanded={isOpen}
          className="inline-flex items-center gap-2 rounded-xl border border-zinc-200/80 bg-white px-3 py-1.5 text-xs font-medium text-zinc-700 shadow-2xs transition-colors hover:border-blue-200 hover:bg-blue-50/80 hover:text-blue-950"
        >
          <FileText className="h-3.5 w-3.5 text-blue-600" />
          <span>Referensi Jawaban ({sources.length} chunk)</span>
          <ChevronDown
            className={`h-3.5 w-3.5 transition-transform duration-200 ${
              isOpen ? "rotate-180" : ""
            }`}
          />
        </button>

        {isOpen && (
          <div className="mt-3 space-y-2.5">
            {sources.map((chunk, index) => {
              const cardKey = `${chunk.document_id}-${chunk.chunk_index}-${index}`;
              const isSelected = activeChunkIndex === index;
              const scorePercent = Math.max(0, Math.min(100, chunk.score * 100));

              return (
                <div
                  key={cardKey}
                  className={`group rounded-2xl border p-4 transition-all duration-300 ease-out ${
                    isSelected
                      ? "border-blue-300/90 bg-blue-50/35 shadow-xs"
                      : "border-zinc-200/70 bg-zinc-50/70 hover:border-blue-300/80 hover:bg-blue-50/30 hover:shadow-xs"
                  }`}
                >
                  <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-start">
                    <div className="min-w-0 space-y-0.5">
                      <h4 className="text-sm font-semibold leading-snug text-zinc-900">
                        <span className="-mx-2.5 inline-block rounded-lg bg-transparent px-2.5 py-0.5 transition-all duration-300 ease-out group-hover:bg-blue-100/70 group-hover:text-blue-950">
                          {chunk.heading_hierarchy || chunk.heading}
                        </span>
                      </h4>
                      <p className="text-xs font-medium text-blue-600">
                        {chunk.filename}{" "}
                        <span className="font-mono font-normal text-zinc-400">
                          · Chunk #{chunk.chunk_index + 1}
                        </span>
                      </p>
                    </div>

                    <div className="flex shrink-0 items-center gap-2">
                      <span className="rounded-lg border border-zinc-200/80 bg-white px-2.5 py-1 font-mono text-[11px] font-medium text-zinc-700 transition-colors duration-300 group-hover:border-blue-200/80 group-hover:bg-blue-50/90 group-hover:text-blue-900">
                        {scorePercent.toFixed(1)}%
                      </span>
                      <button
                        type="button"
                        onClick={() => handleCopyChunk(cardKey, chunk.content)}
                        className="inline-flex items-center gap-1 rounded-lg border border-zinc-200/80 bg-white px-2.5 py-1 text-[11px] font-medium text-zinc-600 transition-colors hover:border-blue-200 hover:bg-blue-50/80 hover:text-blue-900"
                      >
                        {copiedKey === cardKey ? (
                          <>
                            <Check className="h-3 w-3 text-blue-600" />
                            <span>Tersalin</span>
                          </>
                        ) : (
                          <>
                            <Copy className="h-3 w-3" />
                            <span>Salin kutipan</span>
                          </>
                        )}
                      </button>
                    </div>
                  </div>

                  <div className="mt-2.5 h-1 w-full overflow-hidden rounded-full bg-zinc-200/70">
                    <div
                      className="h-full rounded-full bg-blue-500/70 transition-all duration-300"
                      style={{ width: `${scorePercent}%` }}
                    />
                  </div>

                  <div className="mt-3 rounded-xl border border-zinc-200/60 bg-white/90 p-3">
                    <MarkdownRenderer content={chunk.content} compact />
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
