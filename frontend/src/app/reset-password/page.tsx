"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState, type FormEvent } from "react";

import { useAuth } from "@/components/auth/AuthProvider";
import { AuthShell } from "@/components/auth/AuthShell";
import { Button, LoadingState, StatusAlert, TextField } from "@/components/ui";
import { ApiClientError } from "@/lib/api-client";
import { authApi } from "@/lib/auth-api";

function ResetPasswordContent() {
  const searchParams = useSearchParams();
  const { restoreSession } = useAuth();

  const [token, setToken] = useState(searchParams.get("token")?.trim() ?? "");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [successMessage, setSuccessMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setErrorMessage(null);

    if (!token.trim()) {
      setErrorMessage("A password reset token is required.");
      return;
    }
    if (newPassword.length < 10 || newPassword.length > 128) {
      setErrorMessage("New password must be between 10 and 128 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setErrorMessage("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await authApi.resetPassword(token.trim(), newPassword);
      setSuccessMessage(res.message);
      setNewPassword("");
      setConfirmPassword("");
      await restoreSession();
    } catch (err) {
      setErrorMessage(
        err instanceof ApiClientError
          ? err.message
          : "Unable to reset password. Request a new reset link."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthShell
      title="Reset your password"
      subtitle="Choosing a new password automatically revokes all existing active sessions."
      footer={
        <Link href="/login" className="font-semibold text-brand-purple hover:underline">
          Back to Sign In
        </Link>
      }
    >
      {errorMessage ? (
        <StatusAlert tone="error" title="Reset failed" description={errorMessage} />
      ) : null}

      {successMessage ? (
        <div className="space-y-4">
          <StatusAlert
            tone="success"
            title="Password updated"
            description={`${successMessage} All previously active sessions have been signed out.`}
          />
          <Link href="/login">
            <Button variant="primary" size="md" className="w-full">
              Sign In With New Password
            </Button>
          </Link>
        </div>
      ) : (
        <form onSubmit={(e) => void handleSubmit(e)} className="space-y-3.5" noValidate>
          <TextField
            label="Reset token"
            name="token"
            type="text"
            required
            value={token}
            onChange={(e) => setToken(e.target.value)}
            placeholder="Paste reset token"
          />
          <TextField
            label="New password"
            name="new_password"
            type="password"
            required
            autoComplete="new-password"
            hint="Use 10–128 characters."
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            placeholder="Minimum 10 characters"
          />
          <TextField
            label="Confirm new password"
            name="confirm_password"
            type="password"
            required
            autoComplete="new-password"
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            placeholder="Re-enter your new password"
          />
          <Button type="submit" variant="primary" size="md" className="w-full" disabled={submitting}>
            {submitting ? "Updating password..." : "Reset Password"}
          </Button>
        </form>
      )}
    </AuthShell>
  );
}

export default function ResetPasswordPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto flex min-h-screen max-w-md items-center justify-center p-6">
          <LoadingState label="Loading password reset..." />
        </div>
      }
    >
      <ResetPasswordContent />
    </Suspense>
  );
}
