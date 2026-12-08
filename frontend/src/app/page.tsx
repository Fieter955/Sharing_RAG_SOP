import { redirect } from "next/navigation";
import { ChatWorkspace } from "@/components/ChatWorkspace";
import { getBackendBaseUrl, getTokenFromCookie } from "@/lib/backend-proxy";
import type { User } from "@/lib/types";

export const dynamic = "force-dynamic";

async function fetchCurrentUser(): Promise<User | null> {
  const token = await getTokenFromCookie();
  if (!token) {
    return null;
  }

  try {
    const res = await fetch(`${getBackendBaseUrl()}/users/me`, {
      method: "GET",
      headers: {
        Authorization: `Bearer ${token}`,
      },
      cache: "no-store",
      signal: AbortSignal.timeout(10_000),
    });
    if (!res.ok) {
      return null;
    }
    return (await res.json()) as User;
  } catch {
    return null;
  }
}

export default async function HomePage() {
  const user = await fetchCurrentUser();
  if (!user) {
    redirect("/login");
  }

  return (
    <div className="h-dvh w-full overflow-hidden bg-white">
      <ChatWorkspace user={user} />
    </div>
  );
}
