"use client";

import { Eye, EyeOff, Lock, LogIn, Mail, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useEffect, useState, type FormEvent } from "react";

import { useAuth } from "@/components/auth/AuthProvider";
import { AuthShell } from "@/components/auth/AuthShell";
import { GoogleOAuthButton } from "@/components/auth/GoogleOAuthButton";
import { Button, LoadingState, StatusAlert, TextField } from "@/components/ui";
import { ApiClientError } from "@/lib/api-client";
import { authApi } from "@/lib/auth-api";
import { sanitizeNextPath } from "@/lib/auth-navigation";

const OAUTH_QUERY_ERRORS: Record<string, { title: string; description: string }> = {
  link_required: {
    title: "Explicit account linking required",
    description:
      "An account with this verified email already exists. Sign in with your email and password, then link Google from Account Security settings.",
  },
  email_verification_required: {
    title: "Verify your existing email first",
    description:
      "Your existing CreatorMitra email account is still unverified. Complete email verification before linking Google sign-in.",
  },
};

function LoginContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { status, sessionError, setAuthenticatedUser, restoreSession } = useAuth();

  const nextPath = sanitizeNextPath(searchParams.get("next"));
  const oauthErrorKey = searchParams.get("error");
  const reasonKey = searchParams.get("reason");

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [needsVerification, setNeedsVerification] = useState(false);
  const [resending, setResending] = useState(false);
  const [resendInfo, setResendInfo] = useState<string | null>(null);

  useEffect(() => {
    if (status === "authenticated") {
      router.replace(nextPath);
    }
  }, [status, nextPath, router]);

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setErrorMessage(null);
    setResendInfo(null);
    setNeedsVerification(false);
    setSubmitting(true);

    try {
      const res = await authApi.login({
        email: email.trim(),
        password,
      });
      setAuthenticatedUser(res.user);
      setPassword("");
      await restoreSession();
      router.replace(nextPath);
    } catch (err) {
      if (err instanceof ApiClientError) {
        if (err.code === "EMAIL_VERIFICATION_REQUIRED") {
          setNeedsVerification(true);
        }
        setErrorMessage(err.message);
      } else {
        setErrorMessage("Unable to sign in right now. Please try again.");
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleResend = async () => {
    if (!email.trim()) {
      setErrorMessage("Enter your email address above before requesting a verification link.");
      return;
    }
    setResending(true);
    setResendInfo(null);
    try {
      const res = await authApi.resendVerification(email.trim());
      setResendInfo(res.message);
    } catch (err) {
      setErrorMessage(
        err instanceof ApiClientError ? err.message : "Could not resend verification email."
      );
    } finally {
      setResending(false);
    }
  };

  const queryBanner = oauthErrorKey ? OAUTH_QUERY_ERRORS[oauthErrorKey] : undefined;

  return (
    <AuthShell
      title="Welcome Back"
      subtitle="Login to your CreatorMitra account and continue your creator journey."
      footer={
        <span>
          Don&apos;t have an account?{" "}
          <Link href="/signup" className="font-semibold text-brand-purple hover:underline">
            Create Now &rarr;
          </Link>
        </span>
      }
    >
      {reasonKey === "session_expired" || sessionError ? (
        <StatusAlert
          tone="warning"
          title="Session expired"
          description={sessionError ?? "Your session expired. Sign in again to continue."}
        />
      ) : null}

      {queryBanner ? (
        <StatusAlert
          tone="warning"
          title={queryBanner.title}
          description={queryBanner.description}
        />
      ) : null}

      {errorMessage ? (
        <StatusAlert
          tone="error"
          title={needsVerification ? "Email verification required" : "Sign-in failed"}
          description={errorMessage}
          action={
            needsVerification ? (
              <Button
                variant="outline"
                size="sm"
                disabled={resending}
                onClick={() => void handleResend()}
              >
                {resending ? "Sending..." : "Resend verification email"}
              </Button>
            ) : null
          }
        />
      ) : null}

      {resendInfo ? (
        <StatusAlert tone="info" title="Verification requested" description={resendInfo} />
      ) : null}

      <form onSubmit={(e) => void handleSubmit(e)} className="space-y-4" noValidate>
        <TextField
          label="Email"
          name="email"
          type="email"
          required
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="Enter your email"
          leftIcon={<Mail className="h-4 w-4" />}
        />

        <div className="space-y-2">
          <TextField
            label="Password"
            name="password"
            type={showPassword ? "text" : "password"}
            required
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Enter your password"
            leftIcon={<Lock className="h-4 w-4" />}
            rightAddon={
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? "Hide password" : "Show password"}
                className="rounded-md p-1.5 text-ink-muted hover:text-ink-primary focus-visible:outline-2"
              >
                {showPassword ? (
                  <EyeOff className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <Eye className="h-4 w-4" aria-hidden="true" />
                )}
              </button>
            }
          />
          <div className="flex items-center justify-between gap-2 text-xs">
            <span className="inline-flex items-center gap-1.5 text-ink-muted">
              <ShieldCheck className="h-3.5 w-3.5 text-brand-purple" aria-hidden="true" />
              Secure HttpOnly session
            </span>
            <Link
              href="/forgot-password"
              className="font-medium text-brand-purple hover:underline"
            >
              Forgot password?
            </Link>
          </div>
        </div>

        <Button
          type="submit"
          size="lg"
          disabled={submitting}
          className="h-11 w-full rounded-xl border-0 bg-gradient-to-r from-[#E1306C] via-[#B83295] to-[#833AB4] text-sm font-semibold text-white shadow-md transition hover:opacity-95"
        >
          <LogIn className="h-4 w-4" aria-hidden="true" />
          {submitting ? "Signing in..." : "Sign In"}
        </Button>
      </form>

      <div className="relative flex items-center py-1">
        <div className="flex-grow border-t border-borderSubtle" />
        <span className="mx-3 shrink-0 text-xs font-medium text-ink-muted">
          or continue with
        </span>
        <div className="flex-grow border-t border-borderSubtle" />
      </div>

      <GoogleOAuthButton nextPath={nextPath} label="Continue with Google" />
    </AuthShell>
  );
}

export default function LoginPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto flex min-h-screen max-w-md items-center justify-center p-6">
          <LoadingState label="Loading sign-in..." />
        </div>
      }
    >
      <LoginContent />
    </Suspense>
  );
}
