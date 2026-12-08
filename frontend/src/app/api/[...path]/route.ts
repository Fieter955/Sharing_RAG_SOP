import { NextRequest, NextResponse } from "next/server";
import {
  MAX_PROXY_UPLOAD_BYTES,
  type StreamingRequestInit,
  buildProxyCatchResponse,
  createPassThroughResponse,
  createUpstreamSignal,
  getBackendBaseUrl,
  getTokenFromCookie,
  normalizeBackendPath,
  resolveProxyTimeoutMs,
} from "@/lib/backend-proxy";

const ALLOWED_TOP_LEVEL_PREFIXES = new Set(["documents", "chat", "users", "health"]);

async function handleProxyRequest(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  const { path } = await context.params;
  if (!path || path.length === 0 || !ALLOWED_TOP_LEVEL_PREFIXES.has(path[0])) {
    return NextResponse.json({ detail: "Endpoint proxy tidak diizinkan." }, { status: 404 });
  }

  const targetPath = normalizeBackendPath(path);
  const query = request.nextUrl.search || "";
  const targetUrl = `${getBackendBaseUrl()}/${targetPath}${query}`;

  const headers = new Headers();
  const contentType = request.headers.get("content-type");
  if (contentType) {
    headers.set("Content-Type", contentType);
  }

  const hasBody = !["GET", "HEAD"].includes(request.method.toUpperCase());
  const contentLengthHeader = request.headers.get("content-length");
  if (hasBody && contentLengthHeader) {
    const declaredSize = Number(contentLengthHeader);
    if (Number.isFinite(declaredSize) && declaredSize > MAX_PROXY_UPLOAD_BYTES) {
      return NextResponse.json(
        { detail: "Ukuran unggahan melebihi batas maksimum 15 MB." },
        { status: 413 }
      );
    }
    headers.set("Content-Length", contentLengthHeader);
  }

  const token = await getTokenFromCookie();
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const fetchInit: StreamingRequestInit = {
    method: request.method,
    headers,
    cache: "no-store",
    signal: createUpstreamSignal(request.signal, resolveProxyTimeoutMs(path)),
  };

  if (hasBody && request.body) {
    fetchInit.body = request.body;
    fetchInit.duplex = "half";
  }

  try {
    const backendRes = await fetch(targetUrl, fetchInit);
    return createPassThroughResponse(backendRes);
  } catch (error) {
    return buildProxyCatchResponse(
      error,
      "Gagal meneruskan permintaan ke backend FastAPI."
    );
  }
}

export async function GET(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  return handleProxyRequest(request, context);
}

export async function POST(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  return handleProxyRequest(request, context);
}

export async function PUT(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  return handleProxyRequest(request, context);
}

export async function PATCH(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  return handleProxyRequest(request, context);
}

export async function DELETE(
  request: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  return handleProxyRequest(request, context);
}
