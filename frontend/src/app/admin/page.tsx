import { redirect } from "next/navigation";
import { AdminDashboard } from "@/components/AdminDashboard";
import { Navbar } from "@/components/Navbar";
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

export default async function AdminPage() {
  const user = await fetchCurrentUser();
  if (!user) {
    redirect("/login");
  }
  if (user.role !== "admin") {
    redirect("/");
  }

  return (
    <div className="min-h-screen bg-white">
      <Navbar user={user} />
      <AdminDashboard currentUser={user} />
    </div>
  );
}
