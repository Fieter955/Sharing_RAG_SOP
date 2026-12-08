import { NextResponse } from "next/server";
import { TOKEN_COOKIE_NAME } from "@/lib/backend-proxy";

export async function POST() {
  const response = NextResponse.json({ message: "Berhasil keluar." }, { status: 200 });
  response.cookies.set(TOKEN_COOKIE_NAME, "", {
    httpOnly: true,
    sameSite: "lax",
    path: "/",
    maxAge: 0,
  });
  return response;
}
