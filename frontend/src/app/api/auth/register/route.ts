import { NextRequest } from "next/server";
import {
  type StreamingRequestInit,
  buildProxyCatchResponse,
  createPassThroughResponse,
  createUpstreamSignal,
  getBackendBaseUrl,
} from "@/lib/backend-proxy";

export async function POST(request: NextRequest) {
  try {
    const fetchInit: StreamingRequestInit = {
      method: "POST",
      headers: {
        "Content-Type": request.headers.get("content-type") || "application/json",
      },
      body: request.body,
      duplex: "half",
      cache: "no-store",
      signal: createUpstreamSignal(request.signal, 15_000),
    };

    const backendRes = await fetch(`${getBackendBaseUrl()}/auth/register`, fetchInit);
    return createPassThroughResponse(backendRes);
  } catch (error) {
    return buildProxyCatchResponse(
      error,
      "Tidak dapat terhubung ke layanan registrasi backend."
    );
  }
}
