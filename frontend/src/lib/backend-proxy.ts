import { cookies } from "next/headers";
import { NextResponse } from "next/server";

export const TOKEN_COOKIE_NAME = "sharingrag_token";
export const MAX_PROXY_UPLOAD_BYTES = 16 * 1024 * 1024;

export type StreamingRequestInit = RequestInit & {
  duplex?: "half";
};

export function getBackendBaseUrl(): string {
  return (process.env.BACKEND_INTERNAL_URL || "http://backend:8000").replace(/\/+$/, "");
}

export async function getTokenFromCookie(): Promise<string | undefined> {
  const cookieStore = await cookies();
  return cookieStore.get(TOKEN_COOKIE_NAME)?.value;
}

export function normalizeBackendPath(segments: string[]): string {
  const joined = segments.join("/");
  if (joined === "documents" || joined === "users") {
    return `${joined}/`;
  }
  return joined;
}

export function resolveProxyTimeoutMs(segments: string[]): number {
  const joined = segments.join("/");
  if (joined === "documents/upload") {
    return 300_000;
  }
  if (joined === "chat/ask") {
    return 130_000;
  }
  return 30_000;
}

export function createUpstreamSignal(
  requestSignal?: AbortSignal,
  timeoutMs = 15_000
): AbortSignal {
  const timeoutSignal = AbortSignal.timeout(timeoutMs);
  if (!requestSignal) {
    return timeoutSignal;
  }
  return AbortSignal.any([requestSignal, timeoutSignal]);
}

export function createPassThroughResponse(backendRes: Response): NextResponse {
  if (
    backendRes.status === 204 ||
    backendRes.status === 205 ||
    backendRes.status === 304
  ) {
    return new NextResponse(null, { status: backendRes.status });
  }

  const responseHeaders = new Headers();
  const contentType = backendRes.headers.get("content-type");
  if (contentType) {
    responseHeaders.set("Content-Type", contentType);
  } else {
    responseHeaders.set("Content-Type", "application/json");
  }

  return new NextResponse(backendRes.body, {
    status: backendRes.status,
    headers: responseHeaders,
  });
}

export function buildProxyCatchResponse(
  error: unknown,
  fallbackMessage: string
): NextResponse {
  if (error instanceof Error && error.name === "TimeoutError") {
    return NextResponse.json(
      { detail: "Permintaan ke layanan backend melebihi batas waktu." },
      { status: 504 }
    );
  }
  if (error instanceof Error && error.name === "AbortError") {
    return NextResponse.json(
      { detail: "Permintaan dibatalkan oleh pengguna." },
      { status: 499 }
    );
  }
  return NextResponse.json({ detail: fallbackMessage }, { status: 502 });
}

export function buildBackendErrorResponse(status: number, bodyText: string): NextResponse {
  try {
    const parsed = JSON.parse(bodyText);
    return NextResponse.json(parsed, { status });
  } catch {
    return NextResponse.json(
      { detail: bodyText || "Terjadi kesalahan pada layanan backend." },
      { status }
    );
  }
}
