"use client";

import Image from "next/image";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import {
  ArrowRight,
  CheckCircle2,
  Eye,
  EyeOff,
} from "lucide-react";
import { BrandLogo } from "@/components/BrandLogo";

interface AuthFormProps {
  mode: "login" | "register";
  registered?: boolean;
}

export function AuthForm({ mode, registered = false }: AuthFormProps) {
  const router = useRouter();
  const isRegister = mode === "register";

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setErrorMessage(null);
    setIsSubmitting(true);

    try {
      if (isRegister) {
        const res = await fetch("/api/auth/register", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ name, email, password }),
        });
        const data = await res.json();
        if (!res.ok) {
          setErrorMessage(data.detail || "Pendaftaran gagal.");
          return;
        }
        router.push("/login?registered=1");
        return;
      }

      const res = await fetch("/api/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      const data = await res.json();
      if (!res.ok) {
        setErrorMessage(data.detail || "Email atau kata sandi salah.");
        return;
      }

      router.push("/");
      router.refresh();
    } catch {
      setErrorMessage("Terjadi gangguan jaringan saat menghubungi server.");
    } finally {
      setIsSubmitting(false);
    }
  }

  return (
    <div className="grid min-h-screen bg-white lg:grid-cols-12">
      <section className="relative hidden flex-col justify-between overflow-hidden border-r border-zinc-200/70 bg-zinc-50 p-10 lg:col-span-6 lg:flex xl:col-span-7 xl:p-14">
        <Image
          src="/auth-visual.png"
          alt=""
          fill
          priority
          unoptimized
          className="object-cover object-center"
        />
        <div className="pointer-events-none absolute inset-0 bg-gradient-to-b from-white/70 via-transparent to-white/80" />

        <div className="relative z-10">
          <BrandLogo size="md" />
        </div>

        <div className="relative z-10 border-t border-zinc-200/70 pt-5">
          <p className="text-sm text-zinc-500">
            Ruang tanya jawab dokumen tim yang ringkas dan mudah ditelusuri.
          </p>
        </div>
      </section>

      <section className="flex items-center justify-center bg-white px-5 py-10 sm:px-10 lg:col-span-6 xl:col-span-5">
        <div className="w-full max-w-md space-y-6">
          <div className="lg:hidden">
            <BrandLogo size="md" subtitle="Basis Pengetahuan Dokumen" />
          </div>

          <div className="rounded-2xl border border-zinc-200/80 bg-zinc-50/70 p-7 shadow-2xs sm:p-8">
            <div className="space-y-1.5">
              <h1 className="font-display text-2xl font-medium tracking-tight text-zinc-900 sm:text-3xl">
                {isRegister ? "Buat Akun Baru" : "Masuk ke SharingRAG"}
              </h1>
              <p className="text-sm leading-relaxed text-zinc-500">
                {isRegister
                  ? "Daftar sebagai pengguna untuk bertanya dan memeriksa sitasi dokumen."
                  : "Gunakan akun Admin atau User Biasa Anda untuk melanjutkan."}
              </p>
            </div>

            {!isRegister && registered && (
              <div className="mt-5 flex items-start gap-2.5 rounded-xl border border-blue-200/80 bg-blue-50/70 px-3.5 py-3 text-xs leading-relaxed text-blue-950">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-blue-600" />
                <span>
                  Pendaftaran berhasil. Silakan masuk menggunakan email dan kata
                  sandi yang baru Anda daftarkan.
                </span>
              </div>
            )}

            <form onSubmit={handleSubmit} className="mt-6 space-y-4">
              {isRegister && (
                <div className="space-y-1.5">
                  <label
                    htmlFor="name"
                    className="block text-xs font-medium text-zinc-700 sm:text-sm"
                  >
                    Nama Lengkap
                  </label>
                  <input
                    id="name"
                    type="text"
                    required
                    minLength={2}
                    value={name}
                    onChange={(e) => setName(e.target.value)}
                    placeholder="Contoh: Nadia Pratama"
                    className="w-full rounded-xl border border-zinc-200 bg-white px-3.5 py-2.5 text-sm text-zinc-900 outline-none transition-all placeholder:text-zinc-400 focus:border-blue-400 focus:ring-3 focus:ring-blue-50"
                  />
                </div>
              )}

              <div className="space-y-1.5">
                <label
                  htmlFor="email"
                  className="block text-xs font-medium text-zinc-700 sm:text-sm"
                >
                  Alamat Email
                </label>
                <input
                  id="email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="nama@perusahaan.com"
                  className="w-full rounded-xl border border-zinc-200 bg-white px-3.5 py-2.5 text-sm text-zinc-900 outline-none transition-all placeholder:text-zinc-400 focus:border-blue-400 focus:ring-3 focus:ring-blue-50"
                />
              </div>

              <div className="space-y-1.5">
                <label
                  htmlFor="password"
                  className="block text-xs font-medium text-zinc-700 sm:text-sm"
                >
                  Kata Sandi
                </label>
                <div className="relative">
                  <input
                    id="password"
                    type={showPassword ? "text" : "password"}
                    required
                    minLength={isRegister ? 8 : 1}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Minimal 8 karakter"
                    className="w-full rounded-xl border border-zinc-200 bg-white py-2.5 pr-10 pl-3.5 text-sm text-zinc-900 outline-none transition-all placeholder:text-zinc-400 focus:border-blue-400 focus:ring-3 focus:ring-blue-50"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    aria-label={
                      showPassword
                        ? "Sembunyikan kata sandi"
                        : "Tampilkan kata sandi"
                    }
                    className="absolute top-1/2 right-2.5 -translate-y-1/2 rounded-lg p-1 text-zinc-400 transition-colors hover:bg-zinc-100 hover:text-zinc-700"
                  >
                    {showPassword ? (
                      <EyeOff className="h-4 w-4" />
                    ) : (
                      <Eye className="h-4 w-4" />
                    )}
                  </button>
                </div>
              </div>

              {errorMessage && (
                <div className="rounded-xl border border-red-200 bg-red-50 px-3.5 py-2.5 text-xs text-red-700 sm:text-sm">
                  {errorMessage}
                </div>
              )}

              <button
                type="submit"
                disabled={isSubmitting}
                className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-zinc-900 px-4 py-2.5 text-sm font-medium text-white shadow-2xs transition-colors hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
              >
                <span>
                  {isSubmitting
                    ? "Memproses..."
                    : isRegister
                      ? "Daftar Sekarang"
                      : "Masuk"}
                </span>
                {!isSubmitting && <ArrowRight className="h-4 w-4" />}
              </button>
            </form>

            <p className="mt-6 border-t border-zinc-200/70 pt-5 text-center text-sm text-zinc-500">
              {isRegister ? (
                <>
                  Sudah punya akun?{" "}
                  <Link
                    href="/login"
                    className="font-medium text-blue-600 hover:underline"
                  >
                    Masuk di sini
                  </Link>
                </>
              ) : (
                <>
                  Belum memiliki akun?{" "}
                  <Link
                    href="/register"
                    className="font-medium text-blue-600 hover:underline"
                  >
                    Daftar akun baru
                  </Link>
                </>
              )}
            </p>
          </div>
        </div>
      </section>
    </div>
  );
}
