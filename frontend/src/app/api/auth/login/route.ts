import { NextRequest, NextResponse } from "next/server";
import {
  TOKEN_COOKIE_NAME,
  buildBackendErrorResponse,
  buildProxyCatchResponse,
  createUpstreamSignal,
  getBackendBaseUrl,
} from "@/lib/backend-proxy";

export async function POST(request: NextRequest) {
  try {
    const body = await request.json();
    const formBody = new URLSearchParams({
      username: String(body.email || "").trim(),
      password: String(body.password || ""),
    });

    const backendRes = await fetch(`${getBackendBaseUrl()}/auth/login`, {
      method: "POST",
      headers: {
        "Content-Type": "application/x-www-form-urlencoded",
      },
      body: formBody.toString(),
      cache: "no-store",
      signal: createUpstreamSignal(request.signal, 15_000),
    });

    const rawText = await backendRes.text();
    if (!backendRes.ok) {
      return buildBackendErrorResponse(backendRes.status, rawText);
    }

    const data = JSON.parse(rawText);
    const response = NextResponse.json({ user: data.user }, { status: 200 });
    response.cookies.set(TOKEN_COOKIE_NAME, data.access_token, {
      httpOnly: true,
      sameSite: "lax",
      secure: process.env.COOKIE_SECURE === "true",
      path: "/",
      maxAge: 60 * 60 * 24,
    });
    return response;
  } catch (error) {
    return buildProxyCatchResponse(
      error,
      "Tidak dapat terhubung ke layanan autentikasi backend."
    );
  }
}
