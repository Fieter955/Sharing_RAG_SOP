"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowUp,
  Check,
  Copy,
  PanelLeft,
  Shield,
  SquarePen,
} from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";
import { ChatSidebar } from "@/components/ChatSidebar";
import { MarkdownRenderer } from "@/components/MarkdownRenderer";
import { RagProgressSteps } from "@/components/RagProgressSteps";
import { SourceChunkDropdown } from "@/components/SourceChunkDropdown";
import { useMobileViewport } from "@/lib/use-mobile-viewport";
import type {
  ChatAskResponse,
  ChatMessage,
  ChatSession,
  ChatSessionDetail,
  DocumentItem,
  User,
} from "@/lib/types";

interface ChatWorkspaceProps {
  user: User;
}

function formatMessageTime(isoDate: string): string {
  try {
    return new Intl.DateTimeFormat("id-ID", {
      hour: "2-digit",
      minute: "2-digit",
    }).format(new Date(isoDate));
  } catch {
    return "";
  }
}

export function ChatWorkspace({ user }: ChatWorkspaceProps) {
  const router = useRouter();
  const [sessions, setSessions] = useState<ChatSession[]>([]);
  const [activeSessionId, setActiveSessionId] = useState<number | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [question, setQuestion] = useState("");
  const [isSending, setIsSending] = useState(false);
  const [isLoadingSession, setIsLoadingSession] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [copiedMsgId, setCopiedMsgId] = useState<number | null>(null);
  const [isDesktopSidebarOpen, setIsDesktopSidebarOpen] = useState(true);
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);

  const { viewportHeight, viewportOffsetTop, isKeyboardOpen } =
    useMobileViewport();

  const messagesContainerRef = useRef<HTMLDivElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);
  const prevKeyboardOpenRef = useRef(false);

  const loadSidebarData = useCallback(async () => {
    try {
      const sessionsPromise = fetch("/api/chat/sessions", {
        cache: "no-store",
      });
      const docsPromise =
        user.role === "admin"
          ? fetch("/api/documents", { cache: "no-store" })
          : Promise.resolve(null);

      const [sessionsRes, docsRes] = await Promise.all([
        sessionsPromise,
        docsPromise,
      ]);

      if (sessionsRes.ok) {
        const sessionList: ChatSession[] = await sessionsRes.json();
        setSessions(sessionList);
      }
      if (docsRes && docsRes.ok) {
        const docList: DocumentItem[] = await docsRes.json();
        setDocuments(docList);
      }
    } catch {
      setErrorMessage("Gagal memuat daftar percakapan.");
    }
  }, [user.role]);

  useEffect(() => {
    loadSidebarData();
  }, [loadSidebarData]);

  useEffect(() => {
    const container = messagesContainerRef.current;
    if (container) {
      container.scrollTo({
        top: container.scrollHeight,
        behavior: "smooth",
      });
    }
  }, [messages, isSending]);

  useEffect(() => {
    const wasOpen = prevKeyboardOpenRef.current;
    prevKeyboardOpenRef.current = isKeyboardOpen;
    if (!wasOpen && isKeyboardOpen && messages.length > 0) {
      const container = messagesContainerRef.current;
      if (container) {
        container.scrollTo({
          top: container.scrollHeight,
          behavior: "auto",
        });
      }
    }
  }, [isKeyboardOpen, messages.length]);

  useEffect(() => {
    const textarea = textareaRef.current;
    if (!textarea) {
      return;
    }
    textarea.style.height = "auto";
    textarea.style.height = `${Math.min(textarea.scrollHeight, 160)}px`;
  }, [question]);

  useEffect(() => {
    if (!isMobileSidebarOpen) {
      return;
    }
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setIsMobileSidebarOpen(false);
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isMobileSidebarOpen]);

  async function handleSelectSession(sessionId: number) {
    setIsMobileSidebarOpen(false);
    setErrorMessage(null);
    setIsLoadingSession(true);
    setActiveSessionId(sessionId);

    try {
      const res = await fetch(`/api/chat/sessions/${sessionId}`, {
        cache: "no-store",
      });
      if (!res.ok) {
        const err = await res.json();
        setErrorMessage(err.detail || "Gagal memuat riwayat sesi.");
        return;
      }
      const detail: ChatSessionDetail = await res.json();
      setMessages(detail.messages);
    } catch {
      setErrorMessage("Terjadi gangguan saat memuat percakapan.");
    } finally {
      setIsLoadingSession(false);
    }
  }

  function handleNewSession() {
    setActiveSessionId(null);
    setMessages([]);
    setErrorMessage(null);
    setIsMobileSidebarOpen(false);
    textareaRef.current?.focus();
  }

  async function handleDeleteSession(
    event: React.MouseEvent<HTMLButtonElement>,
    sessionId: number
  ) {
    event.stopPropagation();
    const res = await fetch(`/api/chat/sessions/${sessionId}`, {
      method: "DELETE",
    });
    if (!res.ok) {
      return;
    }
    setSessions((prev) => prev.filter((item) => item.id !== sessionId));
    if (activeSessionId === sessionId) {
      setActiveSessionId(null);
      setMessages([]);
    }
  }

  async function handleLogout() {
    await fetch("/api/auth/logout", { method: "POST" });
    router.push("/login");
    router.refresh();
  }

  async function handleCopyAnswer(messageId: number, text: string) {
    try {
      await navigator.clipboard.writeText(text);
      setCopiedMsgId(messageId);
      setTimeout(() => setCopiedMsgId(null), 1800);
    } catch {
      setCopiedMsgId(null);
    }
  }

  async function handleAskSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = question.trim();
    if (!trimmed || isSending) {
      return;
    }

    setErrorMessage(null);
    setIsSending(true);
    setQuestion("");

    const optimisticUserMsg: ChatMessage = {
      id: Date.now(),
      role: "user",
      content: trimmed,
      sources: [],
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimisticUserMsg]);

    try {
      const res = await fetch("/api/chat/ask", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: trimmed,
          session_id: activeSessionId,
        }),
      });

      const data = await res.json();
      if (!res.ok) {
        setMessages((prev) =>
          prev.filter((m) => m.id !== optimisticUserMsg.id)
        );
        setQuestion(trimmed);
        setErrorMessage(data.detail || "Gagal memproses pertanyaan RAG.");
        return;
      }

      const askData = data as ChatAskResponse;
      setActiveSessionId(askData.session_id);

      const nowIso = new Date().toISOString();
      const assistantMsg: ChatMessage = {
        id: askData.assistant_message_id,
        role: "assistant",
        content: askData.answer,
        sources: askData.sources,
        created_at: nowIso,
      };
      setMessages((prev) => [...prev, assistantMsg]);
      setSessions((prev) => {
        const existing = prev.find((item) => item.id === askData.session_id);
        const updatedSession: ChatSession = existing
          ? {
              ...existing,
              title: askData.session_title,
              updated_at: nowIso,
            }
          : {
              id: askData.session_id,
              title: askData.session_title,
              created_at: nowIso,
              updated_at: nowIso,
            };
        return [
          updatedSession,
          ...prev.filter((item) => item.id !== askData.session_id),
        ];
      });
    } catch {
      setMessages((prev) => prev.filter((m) => m.id !== optimisticUserMsg.id));
      setQuestion(trimmed);
      setErrorMessage("Koneksi ke server terputus saat memproses pertanyaan.");
    } finally {
      setIsSending(false);
    }
  }

  const activeSessionTitle =
    sessions.find((s) => s.id === activeSessionId)?.title || "Ruang Tanya Jawab";
  const firstName = user.name.trim().split(/\s+/)[0] || user.name;

  return (
    <div
      style={{
        height: viewportHeight ? `${viewportHeight}px` : "100dvh",
        top: `${viewportOffsetTop}px`,
      }}
      className="fixed inset-x-0 top-0 flex w-full overflow-hidden overscroll-none bg-white"
    >
      <ChatSidebar
        user={user}
        sessions={sessions}
        activeSessionId={activeSessionId}
        documents={documents}
        isDesktopOpen={isDesktopSidebarOpen}
        isMobileOpen={isMobileSidebarOpen}
        onToggleDesktop={() => setIsDesktopSidebarOpen((prev) => !prev)}
        onCloseMobile={() => setIsMobileSidebarOpen(false)}
        onSelectSession={handleSelectSession}
        onNewSession={handleNewSession}
        onDeleteSession={handleDeleteSession}
        onLogout={handleLogout}
      />

      <main className="flex h-full min-w-0 flex-1 flex-col overflow-hidden bg-white">
        <header className="flex h-14 shrink-0 touch-none items-center justify-between gap-3 border-b border-zinc-200/70 bg-white/95 px-3 backdrop-blur-xs sm:px-5">
          <div className="flex min-w-0 items-center gap-2">
            <button
              type="button"
              onClick={() => setIsMobileSidebarOpen(true)}
              aria-label="Buka sidebar"
              className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-zinc-600 transition-colors hover:bg-zinc-100 hover:text-zinc-900 lg:hidden"
            >
              <PanelLeft className="h-5 w-5" />
            </button>

            {!isDesktopSidebarOpen && (
              <button
                type="button"
                onClick={() => setIsDesktopSidebarOpen(true)}
                aria-label="Buka sidebar"
                title="Buka sidebar"
                className="hidden h-9 w-9 shrink-0 items-center justify-center rounded-lg text-zinc-600 transition-colors hover:bg-zinc-100 hover:text-zinc-900 lg:inline-flex"
              >
                <PanelLeft className="h-5 w-5" />
              </button>
            )}

            <button
              type="button"
              onClick={handleNewSession}
              aria-label="Percakapan baru"
              title="Percakapan baru"
              className={`inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-zinc-600 transition-colors hover:bg-blue-50/70 hover:text-blue-900 ${
                isDesktopSidebarOpen ? "lg:hidden" : "lg:inline-flex"
              }`}
            >
              <SquarePen className="h-4 w-4" />
            </button>

            <h1 className="truncate text-sm font-semibold text-zinc-900 sm:text-base">
              {activeSessionTitle}
            </h1>
          </div>

          {user.role === "admin" && (
            <div className="flex shrink-0 items-center gap-2">
              <Link
                href="/admin"
                className="hidden items-center gap-1.5 rounded-lg border border-zinc-200/80 bg-white px-3 py-1.5 text-xs font-medium text-zinc-700 shadow-2xs transition-colors hover:border-blue-200 hover:bg-blue-50/70 hover:text-blue-950 sm:inline-flex"
              >
                <Shield className="h-3.5 w-3.5 text-blue-600" />
                <span>Panel Admin</span>
              </Link>
            </div>
          )}
        </header>

        <div
          ref={messagesContainerRef}
          className={`scrollbar-subtle min-h-0 flex-1 overflow-y-auto overscroll-y-contain ${
            messages.length === 0 && !isLoadingSession ? "surface-aura" : ""
          }`}
        >
          <div className="mx-auto flex min-h-full w-full max-w-4xl flex-col px-3 py-6 sm:px-6 sm:py-8">
            {isLoadingSession ? (
              <div className="my-auto space-y-4 py-12">
                <div className="mx-auto max-w-md space-y-3 rounded-2xl border border-zinc-200/70 bg-zinc-50/70 p-6 text-center">
                  <div className="mx-auto h-3 w-28 rounded-full bg-zinc-200/80" />
                  <div className="mx-auto h-3 w-48 rounded-full bg-zinc-200/60" />
                  <p className="pt-1 text-xs text-zinc-500">
                    Memuat riwayat percakapan dan sitasi chunk...
                  </p>
                </div>
              </div>
            ) : messages.length === 0 ? (
              <div className="my-auto py-4 sm:py-8">
                <div className="mx-auto max-w-2xl text-center">
                  <div className="mb-4 flex justify-center">
                    <BrandLogo size="lg" showWordmark={false} />
                  </div>
                  <h2 className="font-display text-3xl font-medium tracking-tight text-zinc-900 sm:text-4xl">
                    Halo {firstName}, apa yang ingin Anda telusuri hari ini?
                  </h2>
                </div>
              </div>
            ) : (
              <div className="space-y-6">
                {messages.map((msg) => (
                  <div
                    key={msg.id}
                    className={`flex ${
                      msg.role === "user" ? "justify-end" : "justify-start"
                    }`}
                  >
                    {msg.role === "user" ? (
                      <div className="max-w-[85%] space-y-1.5 sm:max-w-[75%]">
                        <div className="rounded-2xl border border-zinc-200/70 bg-zinc-100/90 px-4 py-3 text-sm leading-relaxed whitespace-pre-wrap text-zinc-900 shadow-2xs">
                          {msg.content}
                        </div>
                        <p className="px-1 text-right font-mono text-[10px] text-zinc-400">
                          {formatMessageTime(msg.created_at)}
                        </p>
                      </div>
                    ) : (
                      <div className="w-full rounded-2xl border border-zinc-200/70 bg-white p-5 shadow-2xs sm:p-6">
                        <div className="mb-3.5 flex items-center justify-between gap-3 border-b border-zinc-100 pb-3">
                          <div className="flex items-center gap-2.5">
                            <BrandLogo size="sm" showWordmark={false} />
                            <div>
                              <p className="text-xs font-semibold text-zinc-900">
                                Asisten SharingRAG
                              </p>
                              <p className="font-mono text-[10px] text-zinc-400">
                                {formatMessageTime(msg.created_at) || "Terverifikasi"}
                              </p>
                            </div>
                          </div>

                          <button
                            type="button"
                            onClick={() => handleCopyAnswer(msg.id, msg.content)}
                            className="inline-flex items-center gap-1.5 rounded-lg border border-zinc-200/80 bg-zinc-50/70 px-2.5 py-1 text-[11px] font-medium text-zinc-600 transition-colors hover:border-blue-200 hover:bg-blue-50/70 hover:text-blue-900"
                          >
                            {copiedMsgId === msg.id ? (
                              <>
                                <Check className="h-3 w-3 text-blue-600" />
                                <span>Tersalin</span>
                              </>
                            ) : (
                              <>
                                <Copy className="h-3 w-3" />
                                <span>Salin jawaban</span>
                              </>
                            )}
                          </button>
                        </div>

                        <MarkdownRenderer content={msg.content} />
                        <SourceChunkDropdown sources={msg.sources} />
                      </div>
                    )}
                  </div>
                ))}

                {isSending && (
                  <div className="flex justify-start">
                    <div className="w-full space-y-3 rounded-2xl border border-zinc-200/70 bg-white p-5 shadow-2xs">
                      <div className="flex items-center gap-2.5">
                        <BrandLogo size="sm" showWordmark={false} />
                        <div>
                          <p className="text-xs font-semibold text-zinc-900">
                            Asisten SharingRAG
                          </p>
                          <p className="text-[11px] text-zinc-500">
                            Sedang memproses pipeline RAG...
                          </p>
                        </div>
                      </div>
                      <RagProgressSteps />
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>

        <div
          className={`shrink-0 touch-none border-t border-zinc-100 bg-white/95 px-3 pt-3 backdrop-blur-xs sm:px-6 ${
            isKeyboardOpen
              ? "pb-2.5 sm:pb-5"
              : "pb-[max(0.75rem,env(safe-area-inset-bottom))] sm:pb-5"
          }`}
        >
          <div className="mx-auto w-full max-w-4xl">
            {errorMessage && (
              <div className="mb-2.5 rounded-xl border border-red-200 bg-red-50 px-3.5 py-2 text-xs text-red-700">
                {errorMessage}
              </div>
            )}

            <form
              onSubmit={handleAskSubmit}
              className="flex items-end gap-2 rounded-2xl border border-zinc-200/90 bg-white p-2 shadow-sm transition-all duration-200 focus-within:border-blue-300 focus-within:ring-4 focus-within:ring-blue-50"
            >
              <textarea
                ref={textareaRef}
                rows={1}
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                onFocus={() => {
                  if (window.scrollY !== 0) {
                    window.scrollTo(0, 0);
                  }
                }}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    e.currentTarget.form?.requestSubmit();
                  }
                }}
                placeholder="Tulis pertanyaan Anda tentang isi dokumen di sini..."
                className="scrollbar-subtle max-h-40 min-h-[40px] flex-1 touch-pan-y resize-none overflow-y-auto bg-transparent px-3 py-2 text-base text-zinc-900 outline-none placeholder:text-zinc-400 sm:text-sm"
              />
              <button
                type="submit"
                disabled={isSending || !question.trim()}
                aria-label="Kirim pertanyaan"
                className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-zinc-900 text-white shadow-2xs transition-colors hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-zinc-200 disabled:text-zinc-400"
              >
                <ArrowUp className="h-4 w-4" />
              </button>
            </form>

            <p className="mt-2 hidden text-center text-[11px] text-zinc-400 sm:block">
              Tekan <kbd className="font-mono text-zinc-500">Enter</kbd> untuk mengirim ·{" "}
              <kbd className="font-mono text-zinc-500">Shift+Enter</kbd> untuk baris baru
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
