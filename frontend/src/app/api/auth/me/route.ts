import { NextRequest, NextResponse } from "next/server";
import {
  buildProxyCatchResponse,
  createPassThroughResponse,
  createUpstreamSignal,
  getBackendBaseUrl,
  getTokenFromCookie,
} from "@/lib/backend-proxy";

export async function GET(request: NextRequest) {
  const token = await getTokenFromCookie();
  if (!token) {
    return NextResponse.json({ detail: "Belum masuk." }, { status: 401 });
  }

  try {
    const backendRes = await fetch(`${getBackendBaseUrl()}/users/me`, {
      method: "GET",
      headers: {
        Authorization: `Bearer ${token}`,
      },
      cache: "no-store",
      signal: createUpstreamSignal(request.signal, 15_000),
    });

    return createPassThroughResponse(backendRes);
  } catch (error) {
    return buildProxyCatchResponse(
      error,
      "Tidak dapat menghubungi layanan backend."
    );
  }
}
