"use client";

import { useState, type ReactNode } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Check, Copy } from "lucide-react";

interface MarkdownRendererProps {
  content: string;
  compact?: boolean;
}

interface CodeBlockProps {
  language: string;
  code: string;
}

function CodeBlock({ language, code }: CodeBlockProps) {
  const [copied, setCopied] = useState(false);

  async function handleCopy() {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopied(false);
    }
  }

  return (
    <div className="my-3 overflow-hidden rounded-xl border border-zinc-200/80 bg-zinc-50/80">
      <div className="flex items-center justify-between border-b border-zinc-200/70 bg-white/80 px-3.5 py-2">
        <span className="font-mono text-[11px] font-medium uppercase tracking-wide text-zinc-500">
          {language || "teks"}
        </span>
        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1.5 rounded-md border border-zinc-200/80 bg-white px-2 py-1 text-[11px] font-medium text-zinc-600 transition-colors hover:border-blue-200 hover:bg-blue-50/70 hover:text-blue-900"
        >
          {copied ? (
            <>
              <Check className="h-3 w-3 text-blue-600" />
              <span>Tersalin</span>
            </>
          ) : (
            <>
              <Copy className="h-3 w-3" />
              <span>Salin kode</span>
            </>
          )}
        </button>
      </div>
      <pre className="scrollbar-subtle overflow-x-auto p-3.5 font-mono text-xs leading-relaxed text-zinc-800">
        <code>{code}</code>
      </pre>
    </div>
  );
}

function extractText(node: ReactNode): string {
  if (typeof node === "string" || typeof node === "number") {
    return String(node);
  }
  if (Array.isArray(node)) {
    return node.map(extractText).join("");
  }
  if (node && typeof node === "object" && "props" in node) {
    const props = (node as { props?: { children?: ReactNode } }).props;
    return extractText(props?.children);
  }
  return "";
}

export function MarkdownRenderer({ content, compact = false }: MarkdownRendererProps) {
  return (
    <div
      className={
        compact
          ? "space-y-2 text-xs leading-relaxed text-zinc-700"
          : "space-y-3 text-sm leading-7 text-zinc-800 sm:text-[15px]"
      }
    >
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          h1: ({ children }) => (
            <h1
              className={
                compact
                  ? "mt-2.5 mb-1 font-display text-sm font-semibold tracking-tight text-zinc-900 first:mt-0"
                  : "mt-4 mb-2 font-display text-xl font-medium tracking-tight text-zinc-900 first:mt-0"
              }
            >
              {children}
            </h1>
          ),
          h2: ({ children }) => (
            <h2
              className={
                compact
                  ? "mt-2 mb-1 text-xs font-semibold tracking-tight text-zinc-900 first:mt-0"
                  : "mt-4 mb-2 text-base font-semibold tracking-tight text-zinc-900 first:mt-0"
              }
            >
              {children}
            </h2>
          ),
          h3: ({ children }) => (
            <h3
              className={
                compact
                  ? "mt-2 mb-1 text-xs font-semibold text-zinc-900 first:mt-0"
                  : "mt-3 mb-1.5 text-sm font-semibold text-zinc-900 first:mt-0"
              }
            >
              {children}
            </h3>
          ),
          p: ({ children }) => (
            <p className={compact ? "leading-relaxed text-zinc-700" : "leading-7 text-zinc-800"}>
              {children}
            </p>
          ),
          ul: ({ children }) => (
            <ul className="my-2 list-disc space-y-1.5 pl-5 text-zinc-800 marker:text-blue-500/80">
              {children}
            </ul>
          ),
          ol: ({ children }) => (
            <ol className="my-2 list-decimal space-y-1.5 pl-5 text-zinc-800 marker:font-mono marker:text-xs marker:text-blue-600">
              {children}
            </ol>
          ),
          li: ({ children }) => <li className="leading-relaxed">{children}</li>,
          strong: ({ children }) => (
            <strong className="font-semibold text-zinc-900">{children}</strong>
          ),
          blockquote: ({ children }) => (
            <blockquote className="my-3 rounded-r-xl border-l-2 border-blue-300 bg-blue-50/35 py-2 pr-3.5 pl-4 text-sm text-zinc-700 italic">
              {children}
            </blockquote>
          ),
          hr: () => <hr className="my-4 border-zinc-200/70" />,
          a: ({ href, children }) => (
            <a
              href={href}
              target="_blank"
              rel="noopener noreferrer"
              className="font-medium text-blue-600 underline decoration-blue-200 underline-offset-4 transition-colors hover:text-blue-800 hover:decoration-blue-400"
            >
              {children}
            </a>
          ),
          table: ({ children }) => (
            <div
              className={`scrollbar-subtle overflow-x-auto rounded-xl border border-zinc-200/80 bg-white ${
                compact ? "my-2" : "my-3"
              }`}
            >
              <table
                className={`w-full border-collapse text-left ${
                  compact ? "text-[11px]" : "text-xs sm:text-sm"
                }`}
              >
                {children}
              </table>
            </div>
          ),
          thead: ({ children }) => (
            <thead className="border-b border-zinc-200/80 bg-zinc-50/90 text-zinc-700">
              {children}
            </thead>
          ),
          th: ({ children }) => (
            <th
              className={
                compact
                  ? "px-2.5 py-1.5 text-[11px] font-semibold tracking-wide text-zinc-700"
                  : "px-3.5 py-2.5 text-xs font-semibold tracking-wide text-zinc-700"
              }
            >
              {children}
            </th>
          ),
          td: ({ children }) => (
            <td
              className={
                compact
                  ? "border-t border-zinc-100 px-2.5 py-1.5 align-top text-zinc-700"
                  : "border-t border-zinc-100 px-3.5 py-2.5 align-top text-zinc-700"
              }
            >
              {children}
            </td>
          ),
          pre: ({ children }) => {
            const childElement = Array.isArray(children) ? children[0] : children;
            let language = "";
            if (
              childElement &&
              typeof childElement === "object" &&
              "props" in childElement
            ) {
              const className = (childElement as { props?: { className?: string } }).props
                ?.className;
              const match = /language-([^\s]+)/.exec(className || "");
              language = match ? match[1] : "";
            }
            const rawCode = extractText(children).replace(/\n$/, "");
            return <CodeBlock language={language} code={rawCode} />;
          },
          code: ({ className, children }) => {
            const isBlock = Boolean(className);
            if (isBlock) {
              return <code className={className}>{children}</code>;
            }
            return (
              <code className="rounded-md border border-zinc-200/70 bg-zinc-100/80 px-1.5 py-0.5 font-mono text-[0.85em] text-zinc-800">
                {children}
              </code>
            );
          },
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
