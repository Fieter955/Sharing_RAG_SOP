import { AuthForm } from "@/components/AuthForm";

interface LoginPageProps {
  searchParams: Promise<{ registered?: string }>;
}

export default async function LoginPage({ searchParams }: LoginPageProps) {
  const params = await searchParams;
  const registered = params?.registered === "1";
  return <AuthForm mode="login" registered={registered} />;
}
