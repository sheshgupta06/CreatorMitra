"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";

import { AuthShell } from "@/components/auth/AuthShell";
import { Button, StatusAlert, TextField } from "@/components/ui";
import { ApiClientError } from "@/lib/api-client";
import { authApi } from "@/lib/auth-api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [submittedMessage, setSubmittedMessage] = useState<string | null>(null);
  const [externalDelivered, setExternalDelivered] = useState<boolean>(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setErrorMessage(null);
    setSubmittedMessage(null);
    setSubmitting(true);

    try {
      const res = await authApi.forgotPassword(email.trim());
      setExternalDelivered(res.email_delivered_externally);
      setSubmittedMessage(res.message);
    } catch (err) {
      setErrorMessage(
        err instanceof ApiClientError
          ? err.message
          : "Unable to process password reset request right now."
      );
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <AuthShell
      title="Forgot your password?"
      subtitle="Enter your account email and we will send reset instructions if eligible."
      footer={
        <Link href="/login" className="font-semibold text-brand-purple hover:underline">
          Back to Sign In
        </Link>
      }
    >
      {errorMessage ? (
        <StatusAlert tone="error" title="Request failed" description={errorMessage} />
      ) : null}

      {submittedMessage ? (
        <StatusAlert
          tone={externalDelivered ? "success" : "info"}
          title="Password reset requested"
          description={
            externalDelivered
              ? submittedMessage
              : `${submittedMessage} (Local in-memory capture mode active.)`
          }
        />
      ) : null}

      <form onSubmit={(e) => void handleSubmit(e)} className="space-y-3.5" noValidate>
        <TextField
          label="Account email address"
          name="email"
          type="email"
          required
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="you@example.com"
        />
        <Button type="submit" variant="primary" size="md" className="w-full" disabled={submitting}>
          {submitting ? "Sending request..." : "Send Reset Link"}
        </Button>
      </form>
    </AuthShell>
  );
}
