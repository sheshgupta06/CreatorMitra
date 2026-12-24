"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useEffect, useRef, useState, type FormEvent } from "react";

import { AuthShell } from "@/components/auth/AuthShell";
import { Button, LoadingState, StatusAlert, TextField } from "@/components/ui";
import { ApiClientError } from "@/lib/api-client";
import { authApi } from "@/lib/auth-api";

function VerifyEmailContent() {
  const searchParams = useSearchParams();
  const initialToken = searchParams.get("token")?.trim() ?? "";

  const [tokenInput, setTokenInput] = useState(initialToken);
  const [resendEmail, setResendEmail] = useState("");
  const [verifying, setVerifying] = useState(Boolean(initialToken));
  const [verifiedMessage, setVerifiedMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [resendMessage, setResendMessage] = useState<string | null>(null);
  const [resending, setResending] = useState(false);
  const autoVerificationStarted = useRef(false);

  useEffect(() => {
    if (!initialToken || autoVerificationStarted.current) {
      return;
    }
    autoVerificationStarted.current = true;
    let active = true;
    const runVerify = async () => {
      setVerifying(true);
      setErrorMessage(null);
      try {
        const res = await authApi.verifyEmail(initialToken);
        if (active) {
          setVerifiedMessage(res.message);
        }
      } catch (err) {
        if (active) {
          setErrorMessage(
            err instanceof ApiClientError
              ? err.message
              : "Verification failed. Request a new verification link below."
          );
        }
      } finally {
        if (active) {
          setVerifying(false);
        }
      }
    };
    void runVerify();
    return () => {
      active = false;
    };
  }, [initialToken]);

  const handleManualVerify = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!tokenInput.trim()) {
      setErrorMessage("Enter a verification token.");
      return;
    }
    setVerifying(true);
    setErrorMessage(null);
    setVerifiedMessage(null);
    try {
      const res = await authApi.verifyEmail(tokenInput.trim());
      setVerifiedMessage(res.message);
    } catch (err) {
      setErrorMessage(
        err instanceof ApiClientError ? err.message : "Invalid or expired verification token."
      );
    } finally {
      setVerifying(false);
    }
  };

  const handleResend = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    if (!resendEmail.trim()) {
      return;
    }
    setResending(true);
    setResendMessage(null);
    setErrorMessage(null);
    try {
      const res = await authApi.resendVerification(resendEmail.trim());
      setResendMessage(res.message);
    } catch (err) {
      setErrorMessage(
        err instanceof ApiClientError ? err.message : "Unable to request verification email."
      );
    } finally {
      setResending(false);
    }
  };

  return (
    <AuthShell
      title="Verify your email"
      subtitle="Email verification is required before signing in to CreatorMitra."
      footer={
        <Link href="/login" className="font-semibold text-brand-purple hover:underline">
          Back to Sign In
        </Link>
      }
    >
      {verifying ? <LoadingState label="Confirming your verification token..." /> : null}

      {verifiedMessage ? (
        <div className="space-y-4">
          <StatusAlert tone="success" title="Email verified" description={verifiedMessage} />
          <Link href="/login">
            <Button variant="primary" size="md" className="w-full">
              Continue to Sign In
            </Button>
          </Link>
        </div>
      ) : null}

      {errorMessage ? (
        <StatusAlert tone="error" title="Verification failed" description={errorMessage} />
      ) : null}

      {!verifiedMessage && !verifying ? (
        <div className="space-y-5">
          <form onSubmit={(e) => void handleManualVerify(e)} className="space-y-3" noValidate>
            <TextField
              label="Verification token"
              name="token"
              type="text"
              value={tokenInput}
              onChange={(e) => setTokenInput(e.target.value)}
              placeholder="Paste token from your verification email"
            />
            <Button type="submit" variant="primary" size="md" className="w-full">
              Verify Email
            </Button>
          </form>

          <div className="border-t border-borderSubtle pt-4">
            <form onSubmit={(e) => void handleResend(e)} className="space-y-3" noValidate>
              <TextField
                label="Need a fresh verification link?"
                name="resend_email"
                type="email"
                value={resendEmail}
                onChange={(e) => setResendEmail(e.target.value)}
                placeholder="you@example.com"
              />
              {resendMessage ? (
                <StatusAlert tone="info" title="Request processed" description={resendMessage} />
              ) : null}
              <Button
                type="submit"
                variant="outline"
                size="sm"
                className="w-full"
                disabled={resending}
              >
                {resending ? "Requesting..." : "Resend Verification Link"}
              </Button>
            </form>
          </div>
        </div>
      ) : null}
    </AuthShell>
  );
}

export default function VerifyEmailPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto flex min-h-screen max-w-md items-center justify-center p-6">
          <LoadingState label="Loading email verification..." />
        </div>
      }
    >
      <VerifyEmailContent />
    </Suspense>
  );
}
